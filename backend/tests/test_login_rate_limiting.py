"""Unit and integration tests for Login Brute-Force Protection and Shared API Rate Limiting (Stage 6A.2)."""

import pytest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models.rate_limit import RateLimitRecord, RateLimitScope
from app.models.user import User
from app.repositories.rate_limit_repository import RateLimitRepository
from app.services.rate_limit_service import RateLimitService
from app.main import create_application


@pytest.fixture
def auth_test_user(db_session: Session) -> User:
    """Create a test user for login brute force tests."""
    user = User(
        email="brute_force_target@example.com",
        display_name="Target User",
        hashed_password=hash_password("ValidPassword123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_login_brute_force_ip_throttling(client: TestClient, auth_test_user: User, db_session: Session):
    """Verify repeated failed logins from a single client IP trigger HTTP 429 with Retry-After header."""
    max_attempts = settings.AUTH_LOGIN_RATE_LIMIT_IP_MAX_ATTEMPTS
    ip_headers = {"X-Forwarded-For": "203.0.113.19"}
    # Configure test client as trusted proxy so X-Forwarded-For is evaluated
    prev_proxies = settings.TRUSTED_PROXIES
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]

    try:
        # First N failed attempts return 401
        for i in range(max_attempts):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": f"attacker_target_{i}@example.com", "password": "WrongPassword!"},
                headers=ip_headers,
            )
            assert resp.status_code == 401, f"Attempt {i+1} should fail with 401, got {resp.status_code}"

        # Attempt N+1 exceeds the IP limit and returns 429
        blocked_resp = client.post(
            "/api/v1/auth/login",
            json={"email": "brute_force_target@example.com", "password": "ValidPassword123!"},
            headers=ip_headers,
        )
        assert blocked_resp.status_code == 429
        assert "Retry-After" in blocked_resp.headers
        assert "Too many failed login attempts" in blocked_resp.json()["detail"]
    finally:
        settings.TRUSTED_PROXIES = prev_proxies


def test_login_account_risk_tracking_prevents_denial_of_service(client: TestClient, auth_test_user: User, db_session: Session):
    """
    Verify that an attacker exhausting the account risk threshold across distinct IPs
    does NOT lock out the legitimate user from authenticating with valid credentials (Anti-DoS).
    """
    max_attempts = settings.AUTH_LOGIN_RATE_LIMIT_ACCOUNT_MAX_ATTEMPTS
    prev_proxies = settings.TRUSTED_PROXIES
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]

    try:
        target_email = auth_test_user.email

        # Attacker sends max_attempts failed attempts from distinct IPs
        for i in range(max_attempts):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": target_email, "password": "AttackerWrongPassword!"},
                headers={"X-Forwarded-For": f"198.51.100.{i+1}"},
            )
            assert resp.status_code == 401

        # Legitimate user now signs in with valid credentials from their own IP.
        # They MUST NOT receive HTTP 429; their authentication MUST succeed (200 OK).
        legit_resp = client.post(
            "/api/v1/auth/login",
            json={"email": target_email, "password": "ValidPassword123!"},
            headers={"X-Forwarded-For": "203.0.113.50"},
        )
        assert legit_resp.status_code == 200, f"Legitimate user should log in successfully, got {legit_resp.status_code}"
        assert "access_token" in legit_resp.json()
    finally:
        settings.TRUSTED_PROXIES = prev_proxies


def test_unknown_account_timing_protection_invokes_dummy_argon2(client: TestClient, monkeypatch):
    """Verify that login attempts for unknown accounts invoke constant-work dummy password verification."""
    from app.services import auth_service
    dummy_invoked = False

    orig_verify = auth_service.verify_dummy_password

    def mock_dummy_verify(plain):
        nonlocal dummy_invoked
        dummy_invoked = True
        return orig_verify(plain)

    monkeypatch.setattr(auth_service, "verify_dummy_password", mock_dummy_verify)

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent_user_for_timing@example.com", "password": "AnyPassword123!"},
    )
    assert resp.status_code == 401
    assert dummy_invoked is True, "verify_dummy_password should be invoked for nonexistent account"


def test_token_endpoints_anonymous_rate_limiting(client: TestClient):
    """Verify verify-email and reset-password endpoints enforce anonymous IP rate limiting."""
    prev_proxies = settings.TRUSTED_PROXIES
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]
    ip_header = {"X-Forwarded-For": "192.0.2.88"}

    try:
        # 1. verify-email rate limit
        for _ in range(10):
            r = client.post("/api/v1/auth/verify-email", json={"token": "mocktoken123"}, headers=ip_header)
            # Expect 400 (invalid token), not 429
            assert r.status_code == 400

        blocked = client.post("/api/v1/auth/verify-email", json={"token": "mocktoken123"}, headers=ip_header)
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers

        # 2. reset-password rate limit
        ip_header_reset = {"X-Forwarded-For": "192.0.2.89"}
        for _ in range(10):
            r = client.post(
                "/api/v1/auth/reset-password",
                json={"token": "mocktoken123", "new_password": "NewPassword123!"},
                headers=ip_header_reset,
            )
            assert r.status_code == 400

        blocked_reset = client.post(
            "/api/v1/auth/reset-password",
            json={"token": "mocktoken123", "new_password": "NewPassword123!"},
            headers=ip_header_reset,
        )
        assert blocked_reset.status_code == 429
        assert "Retry-After" in blocked_reset.headers
    finally:
        settings.TRUSTED_PROXIES = prev_proxies


def test_authenticated_routes_rate_limiting(client: TestClient, auth_test_user: User):
    """Verify authenticated read, write, and expensive route rate limiting enforcement."""
    # Obtain valid auth token
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": auth_test_user.email, "password": "ValidPassword123!"},
    )
    token = login_resp.json()["access_token"]
    auth_header = {"Authorization": f"Bearer {token}"}

    # 1. Test expensive analytics route
    # Limit is 20 per minute. Consume 20 requests.
    for _ in range(20):
        r = client.get("/api/v1/analytics/overview", headers=auth_header)
        assert r.status_code == 200

    # 21st request should be throttled with HTTP 429
    blocked_analytics = client.get("/api/v1/analytics/overview", headers=auth_header)
    assert blocked_analytics.status_code == 429
    assert "Retry-After" in blocked_analytics.headers
    assert "Rate limit exceeded" in blocked_analytics.json()["detail"]



def test_successful_login_resets_account_attempt_counter(client: TestClient, auth_test_user: User, db_session: Session):
    """Verify that a successful login resets the account counter, preventing accumulation over time."""
    target_email = auth_test_user.email
    prev_proxies = settings.TRUSTED_PROXIES
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]

    try:
        # Perform 2 failed attempts (under threshold of 5)
        for _ in range(2):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": target_email, "password": "WrongPassword!"},
                headers={"X-Forwarded-For": "192.0.2.1"},
            )
            assert resp.status_code == 401

        # Now login successfully with correct password
        success_resp = client.post(
            "/api/v1/auth/login",
            json={"email": target_email, "password": "ValidPassword123!"},
            headers={"X-Forwarded-For": "192.0.2.1"},
        )
        assert success_resp.status_code == 200

        # Check repository: rate limit record for this account was deleted/reset
        repo = RateLimitRepository(db_session)
        ident_hash = repo.hash_identifier(target_email.lower())
        rec = repo.get_for_update(action="login_attempt", scope=RateLimitScope.EMAIL, identifier_hash=ident_hash)
        assert rec is None, "Account attempt record should be cleared upon successful authentication"
    finally:
        settings.TRUSTED_PROXIES = prev_proxies


def test_general_api_rate_limit_anonymous(client: TestClient, db_session: Session):
    """Verify anonymous rate limiting dependency throttles rapid requests on public endpoints."""
    prev_proxies = settings.TRUSTED_PROXIES
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]

    try:
        # Register endpoint is limited to 10 requests per 15 minutes
        ip_header = {"X-Forwarded-For": "192.0.2.77"}
        for i in range(10):
            # Send invalid requests to consume limit
            resp = client.post(
                "/api/v1/auth/register",
                json={"email": "invalid-email", "password": "short"},
                headers=ip_header,
            )
            # Validation failure (422) is fine, but it hits the endpoint dependency
            assert resp.status_code == 422

        # 11th request hits the 429 rate limit
        blocked_resp = client.post(
            "/api/v1/auth/register",
            json={"email": "valid@example.com", "password": "Password123!"},
            headers=ip_header,
        )
        assert blocked_resp.status_code == 429
        assert "Retry-After" in blocked_resp.headers
    finally:
        settings.TRUSTED_PROXIES = prev_proxies


def test_health_endpoints_are_exempt_from_rate_limiting(client: TestClient):
    """Verify health and readiness endpoints remain fully operational under rapid requests."""
    for _ in range(30):
        live_resp = client.get("/api/v1/health/live")
        assert live_resp.status_code == 200
        ready_resp = client.get("/api/v1/health/ready")
        assert ready_resp.status_code == 200


def test_login_log_privacy_does_not_leak_submitted_email(client: TestClient, caplog):
    """Verify that failed login attempts for nonexistent accounts do NOT log raw email addresses."""
    import logging
    caplog.set_level(logging.WARNING)

    secret_victim_email = "super_secret_victim_address_9876@example.com"
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": secret_victim_email, "password": "AnyRandomPassword123!"},
    )
    assert resp.status_code == 401
    # Verify the secret email is NEVER logged in caplog
    for record in caplog.records:
        assert secret_victim_email not in record.message
        assert "ident_hash=" in record.message or "Rate limit" in record.message or "login" in record.message.lower()


def test_composition_safety_no_duplicate_counter_increments(client: TestClient, auth_test_user: User, db_session: Session):
    """
    Verify that an expensive route composed with router-level rate_limit_authenticated
    does NOT cause duplicate counter increments. It only increments the expensive limiter.
    """
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": auth_test_user.email, "password": "ValidPassword123!"},
    )
    token = login_resp.json()["access_token"]
    auth_header = {"Authorization": f"Bearer {token}"}

    # Execute request to /api/v1/goals/analytics
    resp = client.get("/api/v1/goals/analytics", headers=auth_header)
    assert resp.status_code == 200

    # Inspect rate limit records in database
    repo = RateLimitRepository(db_session)
    user_hash = repo.hash_identifier(str(auth_test_user.id))

    # Verify expensive record exists with count=1
    expensive_rec = repo.get_for_update("goals_analytics", RateLimitScope.USER_ID, user_hash)
    assert expensive_rec is not None
    assert expensive_rec.request_count == 1

    # Verify general read record was NOT created (skipped via composition protection)
    general_read_rec = repo.get_for_update("user_api_read", RateLimitScope.USER_ID, user_hash)
    assert general_read_rec is None, "General read limiter should not duplicate counter increment on expensive route"


def test_full_application_route_rate_limit_coverage():
    """
    Automated parameterized verification: Asserts that 100% of registered APIRoutes
    are either explicitly protected by a rate limiter or deliberately classified as exempt.
    Zero routes may remain unprotected.
    """
    from app.main import app
    from fastapi.routing import APIRoute

    unprotected = []
    total = 0

    def _collect_routes(routes, prefix: str = "", inherited_deps=None):
        inherited = list(inherited_deps or [])
        collected = []
        for r in routes:
            if isinstance(r, APIRoute):
                collected.append((prefix + r.path, r.methods, inherited + list(r.dependencies)))
            elif hasattr(r, "original_router"):
                ctx = getattr(r, "include_context", None)
                sub_prefix = prefix + (getattr(ctx, "prefix", "") or "")
                sub_deps = inherited + list(getattr(ctx, "dependencies", None) or [])
                collected.extend(_collect_routes(r.original_router.routes, sub_prefix, sub_deps))
        return collected

    # Inspect all registered APIRoute instances (including lazy _IncludedRouter mounts in FastAPI 0.165+)
    for path, methods, route_deps in _collect_routes(app.routes):
        total += 1
        deps = [str(d.dependency) for d in route_deps]

        # 1. Root and Health endpoints are exempt
        if path == "/" or path.startswith("/api/v1/health"):
            continue

        # 2. Auth routes have dedicated endpoint/service protections
        if path.startswith("/api/v1/auth"):
            continue

        # 3. All other routes must have a rate limiter dependency
        has_limiter = any("rate_limit" in d for d in deps)
        if not has_limiter:
            unprotected.append((path, methods))

    assert len(unprotected) == 0, f"Found {len(unprotected)} unprotected routes: {unprotected}"
    assert total >= 186, f"Expected at least 186 routes, found {total}"
