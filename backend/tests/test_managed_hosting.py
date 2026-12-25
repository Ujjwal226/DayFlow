from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.email_service import ResendEmailProvider, SendlibertyEmailProvider, get_email_provider


def test_dockerfile_uses_dynamic_render_port():
    dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
    content = dockerfile.read_text(encoding="utf-8")
    assert "--host 0.0.0.0" in content
    assert "${PORT:-8000}" in content
    assert "--workers 1" in content


def test_resend_email_provider_success(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "resend")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_dummy_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "noreply@dayflow.test")
    monkeypatch.setattr(settings, "EMAIL_FROM_NAME", "DayFlow")

    provider = get_email_provider()
    assert isinstance(provider, ResendEmailProvider)

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("app.services.email_service.httpx.post", return_value=mock_response) as mock_post:
        provider.send_verification_email("user@example.com", "Test User", "https://app.test/verify?t=1")
        mock_post.assert_called_once()
        _, kwargs = mock_post.call_args
        assert kwargs["headers"]["Authorization"] == "Bearer re_test_dummy_key"
        assert kwargs["json"]["to"] == ["user@example.com"]


def test_resend_email_provider_http_error(monkeypatch):
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_dummy_key")
    provider = ResendEmailProvider()

    req = httpx.Request("POST", "https://api.resend.com/emails")
    resp = httpx.Response(502, request=req)
    with patch("app.services.email_service.httpx.post", side_effect=httpx.HTTPStatusError("Bad Gateway", request=req, response=resp)):
        with pytest.raises(RuntimeError, match="HTTP 502"):
            provider.send_password_reset_email("user@example.com", "Test User", "https://app.test/reset?t=1")


def test_resend_email_provider_timeout(monkeypatch):
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_dummy_key")
    provider = ResendEmailProvider()

    with patch("app.services.email_service.httpx.post", side_effect=httpx.TimeoutException("timed out")):
        with pytest.raises(RuntimeError, match="timed out"):
            provider.send_reminder_email("user@example.com", "Test User", "Pay rent")


def test_scheduler_trigger_rejects_missing_or_invalid_token(client, monkeypatch):
    monkeypatch.setattr(settings, "SCHEDULER_TRIGGER_TOKEN", "super-secret-trigger-token")

    r_missing = client.post("/api/v1/internal/scheduler/run")
    assert r_missing.status_code == 401

    r_invalid = client.post(
        "/api/v1/internal/scheduler/run",
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert r_invalid.status_code == 401


def test_scheduler_trigger_valid_token_executes_jobs(client, monkeypatch):
    monkeypatch.setattr(settings, "SCHEDULER_TRIGGER_TOKEN", "super-secret-trigger-token")

    with patch("app.api.v1.endpoints.internal.scheduler_runner.run_due_jobs_once", return_value={"due_reminders": 2}) as mock_run:
        resp = client.post(
            "/api/v1/internal/scheduler/run",
            headers={"Authorization": "Bearer super-secret-trigger-token"},
        )
        assert resp.status_code == 200
        assert resp.json() == {"status": "completed", "jobs": {"due_reminders": 2}}
        mock_run.assert_called_once()


def test_scheduler_trigger_rejects_concurrent_execution(client, monkeypatch):
    monkeypatch.setattr(settings, "SCHEDULER_TRIGGER_TOKEN", "super-secret-trigger-token")

    from app.api.v1.endpoints import internal

    assert internal._trigger_lock.acquire(blocking=False)
    try:
        resp = client.post(
            "/api/v1/internal/scheduler/run",
            headers={"X-Scheduler-Token": "super-secret-trigger-token"},
        )
        assert resp.status_code == 409
    finally:
        internal._trigger_lock.release()


def test_scheduler_trigger_respects_postgres_advisory_lock(client, monkeypatch):
    monkeypatch.setattr(settings, "SCHEDULER_TRIGGER_TOKEN", "super-secret-trigger-token")
    from app.core.scheduler_runner import scheduler_runner

    with patch.object(scheduler_runner.leader, "is_postgresql", return_value=True), \
         patch.object(scheduler_runner.leader, "try_acquire", return_value=False):
        resp = client.post(
            "/api/v1/internal/scheduler/run",
            headers={"Authorization": "Bearer super-secret-trigger-token"},
        )
        assert resp.status_code == 409


def test_sendliberty_verification_and_reset_arbitrary_recipients(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "sendliberty")
    monkeypatch.setattr(settings, "SENDLIBERTY_API_KEY", "sl_test_dummy_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "sender@gmail.com")
    monkeypatch.setattr(settings, "EMAIL_FROM_NAME", "DayFlow")

    provider = get_email_provider()
    assert isinstance(provider, SendlibertyEmailProvider)

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("app.services.email_service.httpx.post", return_value=mock_response) as mock_post:
        provider.send_verification_email(
            "alice@example.org",
            "Alice",
            "https://dayflow-3sv.pages.dev/verify-email?token=abc",
        )
        provider.send_password_reset_email(
            "bob@company.io",
            "Bob",
            "https://dayflow-3sv.pages.dev/reset-password?token=xyz",
        )
        assert mock_post.call_count == 2
        first_call = mock_post.call_args_list[0].kwargs
        second_call = mock_post.call_args_list[1].kwargs
        assert first_call["headers"]["Authorization"] == "Bearer sl_test_dummy_key"
        assert first_call["json"]["from"] == "DayFlow <sender@gmail.com>"
        assert first_call["json"]["to"] == "alice@example.org"
        assert second_call["json"]["to"] == "bob@company.io"


def test_sendliberty_invalid_config_fails_clearly(monkeypatch):
    monkeypatch.setattr(settings, "SENDLIBERTY_API_KEY", "")
    monkeypatch.setattr(settings, "EMAIL_FROM", "sender@gmail.com")
    with pytest.raises(ValueError, match="SENDLIBERTY_API_KEY"):
        SendlibertyEmailProvider()

    monkeypatch.setattr(settings, "SENDLIBERTY_API_KEY", "sl_test_dummy_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "")
    with pytest.raises(ValueError, match="EMAIL_FROM"):
        SendlibertyEmailProvider()


def test_sendliberty_auth_error_does_not_retry(monkeypatch):
    monkeypatch.setattr(settings, "SENDLIBERTY_API_KEY", "sl_test_dummy_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "sender@gmail.com")
    provider = SendlibertyEmailProvider()

    req = httpx.Request("POST", "https://sendliberty.com/api/send")
    resp = httpx.Response(401, request=req)
    with patch(
        "app.services.email_service.httpx.post",
        side_effect=httpx.HTTPStatusError("Unauthorized", request=req, response=resp),
    ) as mock_post:
        with pytest.raises(RuntimeError, match="HTTP 401"):
            provider.send_verification_email("user@example.com", "User", "https://dayflow-3sv.pages.dev/verify")
        assert mock_post.call_count == 1


def test_sendliberty_rate_limit_429_respects_retry_after(monkeypatch):
    monkeypatch.setattr(settings, "SENDLIBERTY_API_KEY", "sl_test_dummy_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "sender@gmail.com")
    provider = SendlibertyEmailProvider()

    req = httpx.Request("POST", "https://sendliberty.com/api/send")
    resp_429 = httpx.Response(429, request=req, headers={"Retry-After": "0"})
    resp_ok = MagicMock()
    resp_ok.raise_for_status.return_value = None

    with patch("app.services.email_service.time.sleep") as mock_sleep, patch(
        "app.services.email_service.httpx.post",
        side_effect=[httpx.HTTPStatusError("Rate Limited", request=req, response=resp_429), resp_ok],
    ) as mock_post:
        provider.send_password_reset_email("user@example.com", "User", "https://dayflow-3sv.pages.dev/reset")
        assert mock_post.call_count == 2
        mock_sleep.assert_called_once_with(0.0)


def test_sendliberty_timeout_and_5xx(monkeypatch):
    monkeypatch.setattr(settings, "SENDLIBERTY_API_KEY", "sl_test_dummy_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "sender@gmail.com")
    provider = SendlibertyEmailProvider()

    with patch("app.services.email_service.httpx.post", side_effect=httpx.TimeoutException("timed out")) as mock_post:
        with pytest.raises(RuntimeError, match="timed out"):
            provider.send_verification_email("user@example.com", "User", "https://dayflow-3sv.pages.dev/verify")
        assert mock_post.call_count == 2

    req = httpx.Request("POST", "https://sendliberty.com/api/send")
    resp_503 = httpx.Response(503, request=req)
    with patch(
        "app.services.email_service.httpx.post",
        side_effect=httpx.HTTPStatusError("Service Unavailable", request=req, response=resp_503),
    ) as mock_post:
        with pytest.raises(RuntimeError, match="HTTP 503"):
            provider.send_password_reset_email("user@example.com", "User", "https://dayflow-3sv.pages.dev/reset")
        assert mock_post.call_count == 2
