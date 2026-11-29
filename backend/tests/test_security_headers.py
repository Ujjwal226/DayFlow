"""Tests for HTTP Security Hardening (Stage 6A.1).

Covers:
1. Presence of modern OWASP security headers (X-Content-Type-Options, X-Frame-Options, Referrer-Policy, CSP).
2. Proper CSP directives in development (with localhost connect-src) vs production (restricted connect-src).
3. HSTS disabled in local HTTP development.
4. HSTS enabled only under explicit configuration and verified HTTPS requests.
5. Trusted-proxy-aware HSTS:
   - Direct HTTPS -> HSTS emitted.
   - Trusted proxy + X-Forwarded-Proto: https -> HSTS emitted.
   - Untrusted client + X-Forwarded-Proto: https -> HSTS NOT emitted.
   - Trusted proxy + X-Forwarded-Proto: http -> HSTS NOT emitted.
   - Plain HTTP without forwarded headers -> HSTS NOT emitted.
6. Swagger / ReDoc / OpenAPI exposure behavior in development vs production.
7. Error responses containing security headers.
8. Preservation of existing CORS headers and credentials handling.
"""

import pytest
from fastapi.testclient import TestClient
from app.core.config import settings
from app.main import create_application


@pytest.fixture
def dev_client():
    """Client simulating default development environment."""
    prev_env = settings.APP_ENV
    prev_docs = settings.ENABLE_DOCS
    prev_hsts = settings.ENABLE_HSTS
    prev_proxies = settings.TRUSTED_PROXIES
    prev_csp = settings.CONTENT_SECURITY_POLICY

    settings.APP_ENV = "development"
    settings.ENABLE_DOCS = None
    settings.ENABLE_HSTS = False
    settings.TRUSTED_PROXIES = ["127.0.0.1", "10.0.0.1"]
    settings.CONTENT_SECURITY_POLICY = None

    app = create_application()
    client = TestClient(app)

    yield client

    settings.APP_ENV = prev_env
    settings.ENABLE_DOCS = prev_docs
    settings.ENABLE_HSTS = prev_hsts
    settings.TRUSTED_PROXIES = prev_proxies
    settings.CONTENT_SECURITY_POLICY = prev_csp


@pytest.fixture
def prod_client_docs_disabled():
    """Client simulating production environment with docs disabled by default."""
    prev_env = settings.APP_ENV
    prev_docs = settings.ENABLE_DOCS
    prev_hsts = settings.ENABLE_HSTS
    prev_proxies = settings.TRUSTED_PROXIES
    prev_frontend_url = settings.FRONTEND_URL
    prev_csp = settings.CONTENT_SECURITY_POLICY

    settings.APP_ENV = "production"
    settings.ENABLE_DOCS = None
    settings.ENABLE_HSTS = True
    settings.TRUSTED_PROXIES = ["127.0.0.1", "10.0.0.1"]
    settings.FRONTEND_URL = "https://dayflow.app"
    settings.CONTENT_SECURITY_POLICY = None

    app = create_application()
    client = TestClient(app)

    yield client

    settings.APP_ENV = prev_env
    settings.ENABLE_DOCS = prev_docs
    settings.ENABLE_HSTS = prev_hsts
    settings.TRUSTED_PROXIES = prev_proxies
    settings.FRONTEND_URL = prev_frontend_url
    settings.CONTENT_SECURITY_POLICY = prev_csp


@pytest.fixture
def prod_client_docs_explicitly_enabled():
    """Client simulating production environment with explicit ENABLE_DOCS=True override."""
    prev_env = settings.APP_ENV
    prev_docs = settings.ENABLE_DOCS

    settings.APP_ENV = "production"
    settings.ENABLE_DOCS = True

    app = create_application()
    client = TestClient(app)

    yield client

    settings.APP_ENV = prev_env
    settings.ENABLE_DOCS = prev_docs


def test_security_headers_present_on_standard_endpoint(dev_client):
    """Verify X-Content-Type-Options, X-Frame-Options, Referrer-Policy and CSP on 200 responses."""
    resp = dev_client.get("/")
    assert resp.status_code == 200
    headers = resp.headers

    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "Content-Security-Policy" in headers

    csp = headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "object-src 'none'" in csp
    # Development CSP permits localhost origins in connect-src
    assert "connect-src 'self' http://localhost:5173" in csp


def test_security_headers_present_on_error_response(dev_client):
    """Verify security headers are preserved even on 404 or client error responses."""
    resp = dev_client.get("/non-existent-endpoint-404")
    assert resp.status_code == 404
    headers = resp.headers

    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "Content-Security-Policy" in headers


def test_production_csp_excludes_localhost(prod_client_docs_disabled):
    """Verify production default CSP does not contain localhost connect-src entries."""
    resp = prod_client_docs_disabled.get("/")
    assert resp.status_code == 200
    csp = resp.headers.get("Content-Security-Policy", "")

    assert "default-src 'self'" in csp
    assert "localhost" not in csp
    assert "127.0.0.1" not in csp
    assert "https://dayflow.app" in csp


def test_hsts_absent_in_local_http_development(dev_client):
    """Verify HSTS header is NOT injected during local HTTP development."""
    resp = dev_client.get("/")
    assert resp.status_code == 200
    assert "Strict-Transport-Security" not in resp.headers


def test_hsts_trusted_proxy_forwarded_https(prod_client_docs_disabled):
    """Verify HSTS header is injected when request is from a trusted proxy with X-Forwarded-Proto: https."""
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]
    resp = prod_client_docs_disabled.get("/", headers={"X-Forwarded-Proto": "https"})
    assert resp.status_code == 200
    assert "Strict-Transport-Security" in resp.headers
    assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


def test_hsts_untrusted_client_forwarded_https_rejected(prod_client_docs_disabled):
    """Security Check: Untrusted client sending X-Forwarded-Proto: https MUST NOT receive HSTS."""
    settings.TRUSTED_PROXIES = ["192.168.1.100"]
    resp = prod_client_docs_disabled.get("/", headers={"X-Forwarded-Proto": "https"})
    assert resp.status_code == 200
    assert "Strict-Transport-Security" not in resp.headers


def test_hsts_trusted_proxy_forwarded_http_no_hsts(prod_client_docs_disabled):
    """Verify that a request through a trusted proxy with X-Forwarded-Proto: http does NOT get HSTS."""
    settings.TRUSTED_PROXIES = ["testclient", "127.0.0.1"]
    resp = prod_client_docs_disabled.get("/", headers={"X-Forwarded-Proto": "http"})
    assert resp.status_code == 200
    assert "Strict-Transport-Security" not in resp.headers


def test_hsts_direct_https_request(prod_client_docs_disabled):
    """Verify that a direct HTTPS request (scheme='https') receives HSTS regardless of forwarded headers."""
    resp = prod_client_docs_disabled.get("https://localhost/")
    assert resp.status_code == 200
    assert "Strict-Transport-Security" in resp.headers
    assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


def test_api_documentation_available_in_development(dev_client):
    """Verify /docs, /redoc, and /openapi.json are accessible in development."""
    docs_resp = dev_client.get("/docs")
    assert docs_resp.status_code == 200

    redoc_resp = dev_client.get("/redoc")
    assert redoc_resp.status_code == 200

    openapi_resp = dev_client.get("/openapi.json")
    assert openapi_resp.status_code == 200

    root_resp = dev_client.get("/")
    assert root_resp.json().get("documentation") == "/docs"


def test_api_documentation_disabled_by_default_in_production(prod_client_docs_disabled):
    """Verify /docs, /redoc, and /openapi.json return 404 in production by default."""
    docs_resp = prod_client_docs_disabled.get("/docs")
    assert docs_resp.status_code == 404

    redoc_resp = prod_client_docs_disabled.get("/redoc")
    assert redoc_resp.status_code == 404

    openapi_resp = prod_client_docs_disabled.get("/openapi.json")
    assert openapi_resp.status_code == 404

    root_resp = prod_client_docs_disabled.get("/")
    assert root_resp.json().get("documentation") is None


def test_api_documentation_explicit_override_in_production(prod_client_docs_explicitly_enabled):
    """Verify explicit ENABLE_DOCS=True exposes documentation even when APP_ENV=production."""
    docs_resp = prod_client_docs_explicitly_enabled.get("/docs")
    assert docs_resp.status_code == 200

    root_resp = prod_client_docs_explicitly_enabled.get("/")
    assert root_resp.json().get("documentation") == "/docs"


def test_cors_behavior_preserved(dev_client):
    """Verify standard pre-flight and CORS response headers remain functioning with middleware."""
    resp = dev_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert resp.headers.get("access-control-allow-credentials") == "true"
