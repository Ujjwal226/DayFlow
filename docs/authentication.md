# DayFlow — Authentication Architecture Documentation

## 1. Overview & System Design

DayFlow implements a multi-tenant, production-grade authentication and session management architecture built upon:
- **Argon2id password hashing** using `pwdlib`.
- **Stateless signed JWT access tokens** (short-lived, 15 minutes default).
- **Cryptographically random refresh tokens** (7 days default) stored as SHA-256 hashes in PostgreSQL.
- **HttpOnly, SameSite, Secure cookies** for refresh-token delivery.
- **Refresh-token rotation and token-family reuse detection** to mitigate token theft and replay attacks.
- **CSRF / Origin validation** on state-changing cookie-authenticated endpoints.

---

## 2. Authentication Flows

### A. Registration Flow (`POST /api/v1/auth/register`)
```
Client                          API Endpoint                           Database (PostgreSQL)
  |                                   |                                          |
  |--- POST /auth/register ---------->|                                          |
  |    (email, name, password)        |--- Validate email format & password ----->|
  |                                   |--- Check if email already exists -------->|
  |                                   |    (reject 409 if duplicate)             |
  |                                   |--- Hash password with Argon2id ---------->|
  |                                   |--- Insert new User record -------------->|
  |                                   |    (id=UUID, is_active=True,             |
  |                                   |     is_verified=False)                   |
  |<-- 201 Created -------------------|                                          |
  |    (Safe UserResponse)            |                                          |
```

1. **Email normalization**: Strips whitespace and normalizes to lowercase.
2. **Password complexity**: Validated via Pydantic schemas (min 8 characters, at least 1 letter, at least 1 digit).
3. **Argon2id hashing**: Raw passwords never touch database records or logs.
4. **Safe response**: `hashed_password` is strictly omitted from output schemas.

---

### B. Login Flow (`POST /api/v1/auth/login`)
```
Client                          API Endpoint                           Database (PostgreSQL)
  |                                   |                                          |
  |--- POST /auth/login ------------->|                                          |
  |    (email, password)              |--- Fetch User by normalized email ------>|
  |                                   |--- Verify Argon2id password hash ------->|
  |                                   |    (reject 401 if invalid/not found)     |
  |                                   |    (reject 403 if inactive)              |
  |                                   |--- Mint JWT Access Token (15 min) ------>|
  |                                   |--- Generate secure random refresh token->|
  |                                   |--- Store SHA-256 hash in refresh_tokens->|
  |                                   |    (new family_id=UUID)                  |
  |<-- 200 OK ------------------------|                                          |
  |    Body: { access_token, ... }    |                                          |
  |    Set-Cookie: dayflow_refresh_token (HttpOnly, SameSite=Lax, Path=/api/v1/auth)
```

1. **Constant-time / generic errors**: Unknown emails and invalid passwords both yield `401 Unauthorized: Invalid email or password.`
2. **Access token**: JWT signed with `HS256` and secret key, containing claims (`sub`: user UUID, `jti`: token UUID, `iat`, `exp`, `type`: `access`).
3. **Refresh token cookie**: Emitted strictly in an HttpOnly cookie and never exposed in the JSON response body.

---

### C. Refresh-Token Rotation & Reuse Detection (`POST /api/v1/auth/refresh`)
```
Client                          API Endpoint                           Database (PostgreSQL)
  |                                   |                                          |
  |--- POST /auth/refresh ----------->|                                          |
  |    Cookie: dayflow_refresh_token  |--- Check Origin / Referer (CSRF) --------|
  |    Header: Origin: ...            |--- Compute SHA-256 hash ----------------->|
  |                                   |--- SELECT ... FOR UPDATE (Lock row) ----->|
  |                                   |                                          |
  |    [Scenario 1: Token already revoked (THEFT DETECTED)]                      |
  |                                   |--- Revoke ALL tokens in family_id ------>|
  |                                   |--- Commit & Return 401 Unauthorized ---->|
  |                                   |                                          |
  |    [Scenario 2: Valid Active Token]                                          |
  |                                   |--- Verify user still active ------------>|
  |                                   |--- Mint new JWT access token ----------->|
  |                                   |--- Generate new random refresh token --->|
  |                                   |--- Store new hash with SAME family_id --->|
  |                                   |--- Mark old token revoked & link --------|
  |                                   |    (replaced_by_id = new_token.id)       |
  |<-- 200 OK ------------------------|                                          |
  |    Body: { access_token, ... }    |                                          |
  |    Set-Cookie: dayflow_refresh_token (new token)                             |
```

- **Pessimistic concurrency protection**: Rows are fetched using `with_for_update()` to prevent race conditions during concurrent refresh requests.
- **Family revocation**: If an attacker attempts to replay an old refresh token, DayFlow detects reuse, immediately revokes the entire `family_id` hierarchy, and forces re-authentication.

---

### D. Logout & Logout-All Flow
- **`POST /api/v1/auth/logout`**:
  - Hashes the refresh token from the cookie and marks the record `revoked_at = now()`.
  - Clears the cookie with matching attributes (`Max-Age=0`).
  - Safe and idempotent; succeeds even if cookie is absent or expired.
- **`POST /api/v1/auth/logout-all`**:
  - Protected endpoint requiring a valid JWT access token.
  - Revokes all active refresh tokens for `current_user.id` across all devices.
  - Clears the caller's cookie.

---

### E. Protected Routes (`get_current_user` Dependency)
- Validates the `Authorization: Bearer <JWT>` header.
- Asserts algorithm, expiration, token type (`type == 'access'`), and subject.
- Loads user from PostgreSQL; verifies `user.is_active is True`.
- Injects validated `User` model into endpoint parameters.

---

## 3. Database Schema: `refresh_tokens`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | `UUID` | `False` | Primary Key |
| `user_id` | `UUID` | `False` | Foreign Key (`users.id`, `ON DELETE CASCADE`), indexed |
| `token_hash` | `VARCHAR(64)` | `False` | SHA-256 hash of random token, unique index |
| `family_id` | `UUID` | `False` | Family identifier for token rotation, indexed |
| `expires_at` | `TIMESTAMP WITH TIME ZONE` | `False` | Expiration timestamp, indexed |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `False` | Creation timestamp (`server_default=now()`) |
| `revoked_at` | `TIMESTAMP WITH TIME ZONE` | `True` | Revocation timestamp |
| `replaced_by_id` | `UUID` | `True` | Foreign Key (`refresh_tokens.id`, `ON DELETE SET NULL`) |
| `last_used_at` | `TIMESTAMP WITH TIME ZONE` | `True` | Last usage timestamp |

---

## 4. Security & Environment Configuration

| Setting | Type | Default | Description |
|---|---|---|---|
| `SECRET_KEY` | `str` | `insecure-...` | HMAC signing key (validated against defaults in production) |
| `JWT_ALGORITHM` | `str` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `int` | `15` | Lifetime of access tokens |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `int` | `7` | Lifetime of refresh tokens |
| `REFRESH_COOKIE_NAME` | `str` | `dayflow_refresh_token` | Name of HttpOnly cookie |
| `REFRESH_COOKIE_SECURE` | `bool` | `False` | Enforce HTTPS cookies (required `True` in production) |
| `REFRESH_COOKIE_SAMESITE` | `str` | `lax` | SameSite cookie policy |
| `REFRESH_COOKIE_PATH` | `str` | `/api/v1/auth` | Path restricting cookie transmission |
| `BACKEND_CORS_ORIGINS` | `list` | `["http://localhost:5173", ...]` | Explicit allowed origins for CORS & CSRF checks |


---

## 5. Email Verification & Password Recovery (Implementation 1B.4)

### A. Provider-Independent Architecture
DayFlow decouples email generation from transmission using the `EmailProvider` interface in `backend/app/services/email_service.py`:
- **Development**: `DevelopmentEmailProvider` outputs verification and password reset links to console/logs without making external requests.
- **Production Guard**: Application startup actively verifies `EMAIL_PROVIDER != "development"` when `APP_ENV == "production"`.

### B. Endpoints
- `POST /api/v1/auth/verify-email`: Accepts `{ "token": "<raw_token>" }`. Validates SHA-256 token hash against `security_tokens` and marks user `is_verified=True`.
- `POST /api/v1/auth/resend-verification`: Accepts `{ "email": "..." }`. Dispatches a new verification link without leaking account existence.
- `POST /api/v1/auth/forgot-password`: Accepts `{ "email": "..." }`. Dispatches a password reset link; returns a generic response regardless of whether the email exists.
- `POST /api/v1/auth/reset-password`: Accepts `{ "token": "...", "new_password": "..." }`. Enforces password rules, hashes via Argon2id, marks token used, and revokes all active refresh-token sessions.

### C. Database Table: `security_tokens`
- `id` (`UUID`, PK)
- `user_id` (`UUID`, FK to `users.id` with `ON DELETE CASCADE`)
- `token_type` (`Enum`: `email_verification`, `password_reset`)
- `token_hash` (`VARCHAR(64)`, unique index, storing SHA-256 hash)
- `expires_at` (`TIMESTAMP WITH TIME ZONE`)
- `created_at` (`TIMESTAMP WITH TIME ZONE`, default `now()`)
- `used_at` (`TIMESTAMP WITH TIME ZONE`, nullable)
- `revoked_at` (`TIMESTAMP WITH TIME ZONE`, nullable)

---

## 6. Authentication Email Rate Limiting (Implementation 1B.4.1)

To protect outbound transactional email systems against abuse and deny denial-of-service/enumeration attempts, DayFlow implements database-backed shared rate limiting on:
- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/resend-verification`

### A. Design & Mechanics
1. **Shared PostgreSQL State**: Rather than an ephemeral in-memory dictionary, rate limits are tracked in `rate_limit_records` in PostgreSQL. This coordinates limits across multiple workers/nodes.
2. **Concurrency Safety**: Queries use PostgreSQL row-level locks (`SELECT ... FOR UPDATE`) and `ON CONFLICT DO NOTHING` on `(action, scope, identifier_hash)` to prevent race conditions from bypassing thresholds.
3. **Identifier Protection (Zero PII Storage)**: Client IPs and normalized email addresses are salted and hashed with SHA-256 (`hashlib.sha256(f"{salt}:{identifier}".encode("utf-8")).hexdigest()`) before storage.
4. **Client IP Rate Limit**: Allows a maximum of **3 requests per 15 minutes** per IP. Exceeding this limit immediately raises `429 Too Many Requests` with a standard `Retry-After` header.
5. **Per-Email Cooldown**: Enforces a **2-minute cooldown window** per normalized email. If multiple requests target the same account within 2 minutes, subsequent email deliveries are silently suppressed while preserving the exact generic success message, denying account existence discovery to attackers.
6. **Automatic Record Cleanup**: Expired records (`expires_at < current_time`) are pruned automatically during rate limit checks and can be scheduled periodically.

### B. Database Table: `rate_limit_records`
- `id` (`UUID`, PK)
- `action` (`VARCHAR(50)`, e.g., `forgot_password`, `resend_verification`)
- `scope` (`Enum`: `client_ip`, `email`)
- `identifier_hash` (`VARCHAR(64)`, salted SHA-256 hash)
- `request_count` (`INTEGER`, counter within the window)
- `window_start` (`TIMESTAMP WITH TIME ZONE`)
- `expires_at` (`TIMESTAMP WITH TIME ZONE`, indexed)
- Unique constraint / index: `uq_rate_limit_action_scope_hash (action, scope, identifier_hash)`

### C. Configuration Settings
| Setting | Default | Description |
|---|---|---|
| `AUTH_EMAIL_RATE_LIMIT_IP_MAX_REQUESTS` | `3` | Max email requests per IP window |
| `AUTH_EMAIL_RATE_LIMIT_IP_WINDOW_MINUTES` | `15` | IP rate limit window in minutes |
| `AUTH_EMAIL_COOLDOWN_PER_EMAIL_MINUTES` | `2` | Cooldown period per recipient email address |
| `RATE_LIMIT_SALT` | `dayflow-rate-limit-salt-change-me` | Secret cryptographic salt for IP and email hashes (min 16 chars in production) |
| `TRUSTED_PROXIES` | `[]` | List of reverse proxy IPs or CIDRs whose `X-Forwarded-For` headers are trusted |

### D. Security Considerations
1. **Salt Rotation Impact**: The `RATE_LIMIT_SALT` is combined with client identifiers prior to SHA-256 hashing. **Rotating or changing the salt resets the effective rate-limit identity space**, clearing existing throttles as hashes will change.
2. **Reverse Proxy & Client IP Trust**: DayFlow refuses to trust arbitrary `X-Forwarded-For` or `X-Real-IP` headers by default. Only connections arriving directly from an IP listed in `TRUSTED_PROXIES` will have their forwarded client headers evaluated; untrusted requests use the direct peer IP (`request.client.host`), preventing header spoofing attacks from bypassing limits.
3. **Zero Secret Leakage**: `RATE_LIMIT_SALT` is strictly kept in backend environment variables and is never exposed through API responses or logged in application traces. In production, startup fails if `RATE_LIMIT_SALT` is empty, matches development defaults, or is shorter than 16 characters.

---

## 7. HTTP Security Headers & Production Hardening (Stage 6A.1)

DayFlow implements a dedicated `SecurityHeadersMiddleware` enforcing modern defense-in-depth HTTP response headers across all endpoints.

### A. Implemented Headers & Trusted-Proxy Rules
1. **`X-Content-Type-Options: nosniff`**: Prevents browser MIME-type sniffing and executable payload confusion.
2. **`X-Frame-Options: DENY`**: Legacy defense against UI redressing / clickjacking.
3. **`Referrer-Policy: strict-origin-when-cross-origin`**: Protects privacy by stripping path and query parameters on cross-origin requests while preserving origins on HTTPS requests.
4. **`Content-Security-Policy`**: Restricts resource execution with environment-specific defaults:
   - **Development**: Permits `'self'`, local Vite dev server (`http://localhost:5173`, `http://127.0.0.1:5173`), and local backend API origins in `connect-src`.
   - **Production**: Restricts `connect-src` to `'self'` and explicitly configured production origins (e.g. `FRONTEND_URL`), eliminating all local development host noise.
   - *Directives*:
     ```text
     default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src <connect_src>; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self';
     ```
   - *Note on Styles*: `style-src 'unsafe-inline'` is currently permitted to accommodate dynamic Tailwind CSS inline styling and React transition animations.
   - *Note on Framing*: `frame-ancestors 'none'` provides modern, definitive clickjacking defense superseding `X-Frame-Options`.
5. **`Strict-Transport-Security` (HSTS) with Trusted-Proxy Validation**:
   - Disabled during local HTTP development (`ENABLE_HSTS = False`).
   - Injected only when `ENABLE_HSTS = True` AND the request is genuinely HTTPS.
   - **Trusted Proxy Rule**: If the request arrives over HTTP with `X-Forwarded-Proto: https`, the middleware validates that `request.client.host` is explicitly present in `settings.TRUSTED_PROXIES`. Untrusted external clients sending forged `X-Forwarded-Proto` headers are rejected and do not trigger HSTS emission.
   - Default header: `max-age=31536000` (1 year). Subdomains and preloading can be enabled via `HSTS_INCLUDE_SUBDOMAINS` and `HSTS_PRELOAD`.

### B. Frontend Document CSP Scope & Hosting Responsibilities
- **Backend API Scope**: `SecurityHeadersMiddleware` attaches CSP headers exclusively to HTTP responses served by the FastAPI backend (`/api/v1/*`, `/docs`, etc.). This protects API endpoints against malicious framing, data exfiltration, and Swagger UI code injection.
- **Frontend SPA Hosting Responsibility**: The React frontend is a static Single-Page Application (built via Vite into `frontend/dist/`). In standard production deployments, `index.html` and static assets are served directly by a static web server (such as Nginx, Caddy, or a CDN/edge layer), completely bypassing FastAPI.
- **Production Architecture Requirement**: The production web server (or CDN) hosting `frontend/dist/` must independently configure an appropriate CSP response header for the `index.html` document. While a `<meta http-equiv="Content-Security-Policy">` tag in `index.html` can provide partial client-side enforcement, true frame restriction (`frame-ancestors`) cannot be enforced via meta tags and strictly requires an HTTP response header from the serving host.

### C. Environment-Aware API Documentation
- **Development (`APP_ENV=development`)**:
  - `/docs` (Swagger UI), `/redoc` (ReDoc), and `/openapi.json` are exposed.
  - The API root endpoint `/` advertises `documentation: "/docs"`.
- **Production (`APP_ENV=production`)**:
  - Public documentation is disabled by default (`ENABLE_DOCS = None` evaluates to `False`). `/docs`, `/redoc`, and `/openapi.json` return 404.
  - The API root endpoint `/` returns `documentation: null`.
  - Can be explicitly overridden via `ENABLE_DOCS=True` in `.env` if authorized.

### C. Rate Limiting Inventory & Storage Evaluation
| Category / Endpoint Scope | Scope | Limit | Window | Storage Backend | Multi-Worker Safe | Notes |
|---|---|---|---|---|---|---|
| `POST /api/v1/auth/forgot-password` | Client IP | 3 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Uses `SELECT ... FOR UPDATE` and salted SHA-256 identifier hashing |
| `POST /api/v1/auth/forgot-password` | Email | 1 req | 2 min | PostgreSQL (`rate_limit_records`) | Yes | Silent cooldown; preserves generic 200 response |
| `POST /api/v1/auth/resend-verification` | Client IP | 3 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Evaluated using trusted proxy resolution |
| `POST /api/v1/auth/resend-verification` | Email | 1 req | 2 min | PostgreSQL (`rate_limit_records`) | Yes | Silent cooldown; prevents outbound email flooding |
| `POST /api/v1/auth/login` | Client IP | 5 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Pre-verification hard throttle; raises HTTP 429 with `Retry-After` |
| `POST /api/v1/auth/login` | Account Identifier | 5 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Salted risk tracking; avoids unauthenticated account DoS lockout |
| `POST /api/v1/auth/register` | Client IP | 10 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Anonymous API rate limiting dependency |
| `POST /api/v1/auth/verify-email` | Client IP | 10 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Anonymous token guessing protection |
| `POST /api/v1/auth/reset-password` | Client IP | 10 req | 15 min | PostgreSQL (`rate_limit_records`) | Yes | Anonymous token guessing protection |
| **All Authenticated Reads** (GET across calendar, tasks, projects, finance, notes, goals, reminders, recurring, etc.) | User ID | 300 req | 1 min | PostgreSQL (`rate_limit_records`) | Yes | Enforced router-level via `rate_limit_authenticated()` (300 req/min) |
| **All Authenticated Writes** (POST, PUT, PATCH, DELETE across all modules) | User ID | 120 req | 1 min | PostgreSQL (`rate_limit_records`) | Yes | Enforced router-level via `rate_limit_authenticated()` (120 req/min) |
| **Expensive Analytics & Reporting** (`/analytics/*`, `/finance/analytics`, `/finance/export/csv`, `/focus/analytics`, `/goals/analytics`, `/recurring-tasks/trigger-generation`, `/integrations/google/sync`, `/integrations/insights/dashboard`) | User ID | 20 req | 1 min | PostgreSQL (`rate_limit_records`) | Yes | Dedicated `rate_limit_expensive()` (20 req/min) with composition deduplication |
| `/`, `/api/v1/health/live`, `/api/v1/health/ready` | N/A | Exempt | N/A | N/A | Yes | Unthrottled for reliable container orchestration and health probes |

---

## 8. Login Brute-Force Protection & Shared API Rate Limiting (Stage 6A.2)

### A. Dual-Dimension Login Rate Limiting & Account DoS Mitigation
The login endpoint (`POST /api/v1/auth/login`) evaluates two distinct rate-limiting dimensions:
1. **Client IP Rate Limiting (Hard Throttle)**:
   - Resolved using trusted-proxy rules (`get_client_ip`).
   - Limits password guessing bursts from a single IP address (default: 5 attempts per 15 minutes).
   - Exceeding this limit returns HTTP 429 with `Retry-After: <seconds>`.
2. **Account Identifier Risk Tracking (Anti-DoS Protection)**:
   - Evaluates the normalized, lowercase email address salted and hashed with SHA-256 (`RateLimitScope.EMAIL`).
   - Tracks distributed password guessing attempts targeting a specific account across rotating IP addresses (default: 5 attempts per 15 minutes).
   - **Account Denial-of-Service Mitigation**: Reaching the account risk threshold logs security telemetry without an unconditional pre-credential HTTP 429 lockout. An attacker knowing only a victim's email cannot lock out the legitimate user from authenticating with valid credentials.
   - **Login Log Privacy**: Failed login logs never write raw email addresses or plaintext passwords to application traces. Log entries record only a truncated salted hash of the identifier (`ident_hash=<hash[:16]>`) and client IP.
   - **Constant-Work Password Verification**: When an email is unrecognized, `AuthService` performs constant-time Argon2id password verification against a precomputed static hash (`verify_dummy_password`), using identical parameters (`m=65536,t=3,p=4`) to eliminate timing differentials that would otherwise enable account enumeration.
3. **Response & Security Guarantees**:
   - Generic error messaging (`"Invalid email or password."`) is returned uniformly for incorrect passwords and nonexistent accounts.
   - Counter resets on success: When a user enters valid credentials, `reset_login_rate_limit(client_ip, email)` immediately clears the account-level attempt record in PostgreSQL.

### B. Shared Multi-Worker PostgreSQL Atomicity
DayFlow eliminates in-memory or single-process rate-limiting limitations by using the shared PostgreSQL table `rate_limit_records`:
- **Atomic Seeding & Locking**: When incrementing requests, records are seeded with `request_count = 0` via `INSERT ... ON CONFLICT (action, scope, identifier_hash) DO NOTHING`, followed by `SELECT ... FOR UPDATE` row locking.
- **Lost Update Prevention**: Multi-threaded and multi-worker concurrent requests are serialized at the database row level, preventing race conditions or lost increments.
- **Automatic Window Expiry**: When `window_start` is older than `window_minutes`, the counter resets atomically to `1` and updates `window_start` to the current timestamp.

### C. 100% Comprehensive API Route Coverage & Composition Safety
Stage 6A.2 establishes complete route coverage across all 187 registered FastAPI routes:
- **Exempt Routes (3)**: `/` (Root), `/api/v1/health/live`, `/api/v1/health/ready`.
- **Public & Recovery Routes (10)**: Under `/api/v1/auth/*` with dedicated IP throttles and token cooldowns.
- **Authenticated Read & Write Routes (160)**: Protected router-level across 17 modules via `rate_limit_authenticated()`. Read operations (GET, HEAD) are constrained to 300 req/min; write operations (POST, PUT, PATCH, DELETE) are constrained to 120 req/min by user ID.
- **Expensive Analytics & Sync Routes (14)**: Dedicated 20 req/min policy via `rate_limit_expensive()`.
- **Composition Deduplication**: To avoid double increments on expensive routes enclosed by router-level limiters, `rate_limit_authenticated()` checks `request.url.path in EXPENSIVE_ENDPOINT_PATHS` or `request.state.rate_limited_expensive`, guaranteeing exactly one counter increment per request. Verified via automated regression tests.

### D. Frontend HTTP 429 Handling
The frontend Axios client (`frontend/src/api/client.ts`) handles HTTP 429 responses smoothly:
- Detects HTTP 429 status codes without triggering session termination or token-refresh flows.
- Extracts `Retry-After` seconds and backend `detail` messages, surfacing human-readable retry guidance to users.

### E. Database Schema Update
- Alembic revision `c4d5e6f7a8b9_add_user_id_to_rate_limit_scope.py` added `USER_ID` to the PostgreSQL `rate_limit_scope` enum type, maintaining a linear migration graph.

### F. Configuration Reference
| Configuration Variable | Default | Purpose |
|---|---|---|
| `AUTH_LOGIN_RATE_LIMIT_IP_MAX_ATTEMPTS` | `5` | Max login attempts per IP within window |
| `AUTH_LOGIN_RATE_LIMIT_IP_WINDOW_MINUTES` | `15` | Window duration in minutes for IP login attempts |
| `AUTH_LOGIN_RATE_LIMIT_ACCOUNT_MAX_ATTEMPTS` | `5` | Max login attempts per account email within window |
| `AUTH_LOGIN_RATE_LIMIT_ACCOUNT_WINDOW_MINUTES` | `15` | Window duration in minutes for account login attempts |
| `RATE_LIMIT_GENERAL_ANONYMOUS_MAX_REQUESTS` | `60` | General unauthenticated request limit per minute |
| `RATE_LIMIT_GENERAL_ANONYMOUS_WINDOW_MINUTES` | `1` | General unauthenticated window duration |
| `RATE_LIMIT_AUTHENTICATED_READ_MAX_REQUESTS` | `300` | Authenticated read request limit per minute |
| `RATE_LIMIT_AUTHENTICATED_READ_WINDOW_MINUTES` | `1` | Authenticated read window duration |
| `RATE_LIMIT_AUTHENTICATED_WRITE_MAX_REQUESTS` | `120` | Authenticated write request limit per minute |
| `RATE_LIMIT_AUTHENTICATED_WRITE_WINDOW_MINUTES` | `1` | Authenticated write window duration |
| `RATE_LIMIT_EXPENSIVE_MAX_REQUESTS` | `20` | Expensive action request limit per minute |
| `RATE_LIMIT_EXPENSIVE_WINDOW_MINUTES` | `1` | Expensive action window duration |

### D. Token Encryption Clarification
DayFlow utilizes the Python `cryptography.fernet` library for storing external OAuth credentials (such as Google Calendar access and refresh tokens). **Fernet specification strictly employs AES-128-CBC with PKCS7 padding and HMAC-SHA256 authenticated encryption**, using a 256-bit derived key (128 bits for AES encryption and 128 bits for HMAC authentication). References in earlier notes mentioning "AES-256 Fernet" are corrected accordingly.
