import logging
from typing import List, Optional, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "DayFlow"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "insecure-secret-key-change-me"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/dayflow_db"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10

    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # JWT and Authentication Settings
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "dayflow-api"
    JWT_AUDIENCE: str = "dayflow-client"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Refresh Cookie Settings
    REFRESH_COOKIE_NAME: str = "dayflow_refresh_token"
    REFRESH_COOKIE_SECURE: bool = False
    REFRESH_COOKIE_SAMESITE: str = "lax"
    REFRESH_COOKIE_PATH: str = "/api/v1/auth"

    # Email & Verification Settings
    EMAIL_PROVIDER: str = "development"  # "development" or "smtp"
    EMAIL_FROM: str = "noreply@dayflow.app"
    EMAIL_FROM_NAME: str = "DayFlow"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    VERIFICATION_TOKEN_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 60

    # Rate Limiting Settings for Auth Email Endpoints
    AUTH_EMAIL_RATE_LIMIT_IP_MAX_REQUESTS: int = 3
    AUTH_EMAIL_RATE_LIMIT_IP_WINDOW_MINUTES: int = 15
    AUTH_EMAIL_COOLDOWN_PER_EMAIL_MINUTES: int = 2
    RATE_LIMIT_SALT: str = "dayflow-rate-limit-salt-change-me"

    # Login Brute-Force Rate Limiting (Stage 6A.2)
    AUTH_LOGIN_RATE_LIMIT_IP_MAX_ATTEMPTS: int = 5
    AUTH_LOGIN_RATE_LIMIT_IP_WINDOW_MINUTES: int = 15
    AUTH_LOGIN_RATE_LIMIT_ACCOUNT_MAX_ATTEMPTS: int = 5
    AUTH_LOGIN_RATE_LIMIT_ACCOUNT_WINDOW_MINUTES: int = 15

    # General API Rate Limiting (Stage 6A.2)
    RATE_LIMIT_GENERAL_ANONYMOUS_MAX_REQUESTS: int = 60
    RATE_LIMIT_GENERAL_ANONYMOUS_WINDOW_MINUTES: int = 1
    RATE_LIMIT_AUTHENTICATED_READ_MAX_REQUESTS: int = 300
    RATE_LIMIT_AUTHENTICATED_READ_WINDOW_MINUTES: int = 1
    RATE_LIMIT_AUTHENTICATED_WRITE_MAX_REQUESTS: int = 120
    RATE_LIMIT_AUTHENTICATED_WRITE_WINDOW_MINUTES: int = 1
    RATE_LIMIT_EXPENSIVE_MAX_REQUESTS: int = 20
    RATE_LIMIT_EXPENSIVE_WINDOW_MINUTES: int = 1

    # Background Scheduler & Leader Election Settings (Stage 6B.2)
    SCHEDULER_ENABLED: bool = False
    SCHEDULER_LOCK_ID: int = 84729103  # Stable 64-bit int advisory lock ID for DayFlow scheduler leader
    SCHEDULER_POLL_INTERVAL_SECONDS: int = 30
    SCHEDULER_SHUTDOWN_TIMEOUT_SECONDS: int = 10
    SCHEDULER_TRIGGER_TOKEN: str = ""

    # HTTPS Email Provider Settings (Resend & Sendliberty REST APIs)
    RESEND_API_KEY: str = ""
    RESEND_API_URL: str = "https://api.resend.com/emails"
    SENDLIBERTY_API_KEY: str = ""
    SENDLIBERTY_API_URL: str = "https://sendliberty.com/api/send"
    EMAIL_HTTP_TIMEOUT_SECONDS: float = 10.0

    # Integration & Security Encryption Settings (Fernet: AES-128-CBC + HMAC-SHA256)
    INTEGRATION_ENCRYPTION_KEY: str = "tVv5F3m9J_X8Pq0kL4r2W7yA1c6E9b8D3f5G7h2J4k8="

    # Google Calendar OAuth 2.0 Settings
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:5173/settings/integrations"

    # API Documentation Exposure
    ENABLE_DOCS: Optional[bool] = None  # None: auto (enabled in non-prod, disabled in prod); True/False: explicit override

    # HTTP Security Headers Settings
    ENABLE_SECURITY_HEADERS: bool = True
    ENABLE_HSTS: bool = False  # Enabled in production deployments with verified HTTPS
    HSTS_MAX_AGE_SECONDS: int = 31536000  # 1 year
    HSTS_INCLUDE_SUBDOMAINS: bool = False
    HSTS_PRELOAD: bool = False
    CONTENT_SECURITY_POLICY: Optional[str] = None  # None: auto (env-specific defaults); str: explicit override

    def get_content_security_policy(self) -> str:
        """
        Derive environment-appropriate Content Security Policy.
        
        - If CONTENT_SECURITY_POLICY is explicitly configured, use it directly.
        - In development: connect-src permits local Vite and Uvicorn origins.
        - In production: connect-src restricts to 'self' and configured FRONTEND_URL without localhost noise.
        """
        if self.CONTENT_SECURITY_POLICY:
            return self.CONTENT_SECURITY_POLICY

        if self.APP_ENV == "production":
            connect_origins = ["'self'"]
            if self.FRONTEND_URL and not self.FRONTEND_URL.startswith(("http://localhost", "http://127.0.0.1")):
                connect_origins.append(self.FRONTEND_URL)
            connect_src = " ".join(connect_origins)
        else:
            connect_src = "'self' http://localhost:5173 http://127.0.0.1:5173 http://localhost:8000 http://127.0.0.1:8000"

        return (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "font-src 'self' data:; "
            f"connect-src {connect_src}; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'; "
            "form-action 'self';"
        )

    # Trusted Proxies (IPs or CIDRs whose X-Forwarded-For headers are trusted)
    TRUSTED_PROXIES: Union[List[str], str] = []

    @field_validator("TRUSTED_PROXIES", mode="before")
    @classmethod
    def assemble_trusted_proxies(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    def validate_security(self) -> None:
        """Validate security-critical configuration on application startup."""
        if self.APP_ENV == "production":
            if self.SECRET_KEY in ("insecure-secret-key-change-me", "replace-this-with-a-secure-random-secret-key-in-production"):
                raise ValueError("Insecure SECRET_KEY configured in production environment!")
            if not self.REFRESH_COOKIE_SECURE:
                raise ValueError("REFRESH_COOKIE_SECURE must be True in production!")
            if self.EMAIL_PROVIDER == "development":
                raise ValueError("Development email provider cannot be used in production environment!")
            if self.EMAIL_PROVIDER == "sendliberty":
                if not self.SENDLIBERTY_API_KEY.strip():
                    raise ValueError("SENDLIBERTY_API_KEY must be configured when EMAIL_PROVIDER=sendliberty!")
                if not self.EMAIL_FROM.strip() or self.EMAIL_FROM.endswith(".local"):
                    raise ValueError("A valid EMAIL_FROM sender address must be configured for Sendliberty!")
            if not self.RATE_LIMIT_SALT or self.RATE_LIMIT_SALT in (
                "dayflow-rate-limit-salt-change-me",
                "replace-with-a-secure-salt-for-rate-limiting-in-production",
            ) or len(self.RATE_LIMIT_SALT.strip()) < 16:
                raise ValueError(
                    "Production requires a strong, non-default RATE_LIMIT_SALT (at least 16 characters)!"
                )


settings = Settings()


def setup_logging() -> None:
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
