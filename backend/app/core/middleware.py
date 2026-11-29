"""Security headers middleware for DayFlow HTTP responses.

Applies modern OWASP recommended defense-in-depth HTTP headers to all incoming/outgoing
HTTP responses while preserving compatibility with Vite/React frontend and OAuth flows.
"""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.security import is_ip_in_trusted_proxies


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Enforces essential HTTP response security headers."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if not settings.ENABLE_SECURITY_HEADERS:
            return response

        headers = response.headers

        # 1. Prevent MIME-sniffing
        headers["X-Content-Type-Options"] = "nosniff"

        # 2. Prevent clickjacking / framing
        headers["X-Frame-Options"] = "DENY"

        # 3. Privacy-preserving Referrer Policy
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # 4. Content Security Policy (aligned with React/Vite + local dev/prod API endpoints)
        csp_policy = settings.get_content_security_policy()
        if csp_policy:
            headers["Content-Security-Policy"] = csp_policy

        # 5. Strict Transport Security (HSTS)
        # Security Rule: Only inject HSTS if explicitly enabled AND request is genuinely HTTPS.
        # Direct connection is HTTPS if request.url.scheme == "https".
        # If over HTTP with X-Forwarded-Proto: https, ONLY trust if immediate peer IP is in TRUSTED_PROXIES.
        if settings.ENABLE_HSTS:
            is_https = request.url.scheme == "https"
            if not is_https:
                peer_ip = request.client.host if request.client else None
                if peer_ip and is_ip_in_trusted_proxies(peer_ip):
                    x_forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
                    if x_forwarded_proto == "https":
                        is_https = True

            if is_https:
                hsts_value = f"max-age={settings.HSTS_MAX_AGE_SECONDS}"
                if settings.HSTS_INCLUDE_SUBDOMAINS:
                    hsts_value += "; includeSubDomains"
                if settings.HSTS_PRELOAD:
                    hsts_value += "; preload"
                headers["Strict-Transport-Security"] = hsts_value

        return response
