import ipaddress
import logging
import uuid
from typing import Optional
from urllib.parse import urlparse
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token, is_ip_in_trusted_proxies
from app.db.session import get_db
from app.models.rate_limit import RateLimitScope
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.rate_limit_service import RateLimitService

logger = logging.getLogger("dayflow.auth.dependencies")

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/login",
    auto_error=True,
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Dependency extracting the JWT access token and returning the active authenticated User."""
    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        logger.warning("Access token validation failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_uuid = uuid.UUID(user_id_str)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed user identifier in token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_repo = UserRepository(db)
    user = user_repo.get_by_id(user_uuid)
    if not user:
        logger.warning("Token subject user id=%s not found", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        logger.warning("Authenticated user id=%s is inactive", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account.",
        )

    if not user.is_verified:
        logger.warning("Authenticated user id=%s is unverified", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required.",
        )

    if user.tokens_valid_after is not None:
        token_iat = payload.get("iat")
        valid_after = user.tokens_valid_after
        if valid_after.tzinfo is None:
            from datetime import timezone as dt_timezone
            valid_after = valid_after.replace(tzinfo=dt_timezone.utc)
        if token_iat is None or float(token_iat) < valid_after.timestamp():
            logger.warning("Access token for user id=%s invalidated by tokens_valid_after", user_uuid)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    return user


def validate_csrf_origin(
    request: Request,
    origin: Optional[str] = Header(None),
    referer: Optional[str] = Header(None),
) -> None:
    """Validate Origin/Referer against allowed origins for state-changing cookie operations."""
    # If safe read-only method, skip
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    client_origin = origin
    if not client_origin and referer:
        parsed = urlparse(referer)
        client_origin = f"{parsed.scheme}://{parsed.netloc}"

    # If in test/dev environment and no origin/referer header was sent (e.g. standard curl/direct test), allow
    if not client_origin:
        if settings.APP_ENV != "production":
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing Origin header for state-changing request.",
        )

    allowed = settings.BACKEND_CORS_ORIGINS
    if isinstance(allowed, str):
        allowed = [allowed]

    if client_origin not in allowed:
        logger.warning("CSRF origin validation failed for origin: %s", client_origin)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-site request forgery protection: Origin not allowed.",
        )


# Backward compatibility alias
_is_ip_in_trusted_proxies = is_ip_in_trusted_proxies


def get_client_ip(request: Request) -> str:
    """
    Extract client IP address.

    Security Rule:
    Do not blindly trust arbitrary X-Forwarded-For or X-Real-IP headers.
    Forwarded headers are ONLY evaluated if the immediate connection (peer) originates
    from a configured trusted proxy (settings.TRUSTED_PROXIES).
    Otherwise, the direct peer address (request.client.host) is authoritative.
    """
    peer_ip = "127.0.0.1"
    if request.client and request.client.host:
        peer_ip = request.client.host.strip()

    # If the direct peer is NOT a trusted proxy, ignore all forwarded headers
    if not _is_ip_in_trusted_proxies(peer_ip):
        return peer_ip

    # Peer is a trusted proxy, inspect forwarded headers
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        # The leftmost IP is the original client IP
        client_candidate = forwarded_for.split(",")[0].strip()
        if client_candidate:
            return client_candidate

    real_ip = request.headers.get("X-Real-IP")
    if real_ip and real_ip.strip():
        return real_ip.strip()

    return peer_ip


def rate_limit_anonymous(
    action: str = "anon_api",
    max_requests: Optional[int] = None,
    window_minutes: Optional[int] = None,
):
    """Dependency enforcing shared PostgreSQL rate limits on anonymous/public endpoints by client IP."""
    def dependency(
        request: Request,
        db: Session = Depends(get_db),
        client_ip: str = Depends(get_client_ip),
    ) -> None:
        effective_max = max_requests if max_requests is not None else settings.RATE_LIMIT_GENERAL_ANONYMOUS_MAX_REQUESTS
        effective_window = window_minutes if window_minutes is not None else settings.RATE_LIMIT_GENERAL_ANONYMOUS_WINDOW_MINUTES
        service = RateLimitService(db)
        service.check_api_rate_limit(
            identifier=client_ip,
            scope=RateLimitScope.CLIENT_IP,
            action=action,
            max_requests=effective_max,
            window_minutes=effective_window,
        )

    return dependency


# Set of endpoint paths that enforce a dedicated rate_limit_expensive policy,
# exempting them from the outer general authenticated read/write limiter to prevent duplicate increments.
EXPENSIVE_ENDPOINT_PATHS = {
    "/api/v1/recurring-tasks/trigger-generation",
    "/api/v1/focus/analytics",
    "/api/v1/goals/analytics",
    "/api/v1/finance/analytics",
    "/api/v1/finance/export/csv",
    "/api/v1/integrations/google/sync",
    "/api/v1/integrations/insights/dashboard",
}


def rate_limit_authenticated(
    action: str = "user_api",
    max_requests: Optional[int] = None,
    window_minutes: Optional[int] = None,
):
    """
    Dependency enforcing shared PostgreSQL rate limits on authenticated endpoints by User ID.
    If max_requests is omitted, dynamically differentiates HTTP methods:
    - Safe read methods (GET, HEAD, OPTIONS): RATE_LIMIT_AUTHENTICATED_READ_MAX_REQUESTS (default: 300/min)
    - State-changing write methods (POST, PUT, PATCH, DELETE): RATE_LIMIT_AUTHENTICATED_WRITE_MAX_REQUESTS (default: 120/min)

    Composition Safety:
    If a route applies a dedicated tighter limiter (e.g. rate_limit_expensive), the outer general
    limiter detects the path or request state and skips redundant incrementing, guaranteeing
    exactly one counter increment per request.
    """
    def dependency(
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user),
    ) -> None:
        # If this request matches a dedicated expensive rate limited route, skip outer limiter
        if request.url.path in EXPENSIVE_ENDPOINT_PATHS or getattr(request.state, "rate_limited_expensive", False):
            return

        if max_requests is not None:
            effective_max = max_requests
        else:
            if request.method in ("GET", "HEAD", "OPTIONS"):
                effective_max = settings.RATE_LIMIT_AUTHENTICATED_READ_MAX_REQUESTS
            else:
                effective_max = settings.RATE_LIMIT_AUTHENTICATED_WRITE_MAX_REQUESTS

        if window_minutes is not None:
            effective_window = window_minutes
        else:
            if request.method in ("GET", "HEAD", "OPTIONS"):
                effective_window = settings.RATE_LIMIT_AUTHENTICATED_READ_WINDOW_MINUTES
            else:
                effective_window = settings.RATE_LIMIT_AUTHENTICATED_WRITE_WINDOW_MINUTES

        # Distinguish read vs write action namespace if default action was used
        effective_action = action
        if action == "user_api":
            tier = "read" if request.method in ("GET", "HEAD", "OPTIONS") else "write"
            effective_action = f"user_api_{tier}"

        service = RateLimitService(db)
        service.check_api_rate_limit(
            identifier=str(current_user.id),
            scope=RateLimitScope.USER_ID,
            action=effective_action,
            max_requests=effective_max,
            window_minutes=effective_window,
        )

    return dependency



def rate_limit_expensive(
    action: str = "expensive_api",
    max_requests: Optional[int] = None,
    window_minutes: Optional[int] = None,
):
    """Dependency enforcing tighter shared PostgreSQL rate limits on expensive analytical or sync endpoints."""
    def dependency(
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user),
    ) -> None:
        effective_max = max_requests if max_requests is not None else settings.RATE_LIMIT_EXPENSIVE_MAX_REQUESTS
        effective_window = window_minutes if window_minutes is not None else settings.RATE_LIMIT_EXPENSIVE_WINDOW_MINUTES
        service = RateLimitService(db)
        service.check_api_rate_limit(
            identifier=str(current_user.id),
            scope=RateLimitScope.USER_ID,
            action=action,
            max_requests=effective_max,
            window_minutes=effective_window,
        )
        # Mark request as evaluated so router-level general limiter does not double count
        request.state.rate_limited_expensive = True

    return dependency

