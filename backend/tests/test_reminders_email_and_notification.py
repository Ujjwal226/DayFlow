from unittest.mock import patch
from app.core.security import create_access_token, hash_password
from app.models.user import User
from app.services.email_service import DevelopmentEmailProvider, SMTPEmailProvider


def test_smtp_provider_raises_clear_error_when_host_missing():
    with patch("app.services.email_service.settings.SMTP_HOST", ""):
        try:
            SMTPEmailProvider()
            assert False, "Expected ValueError when SMTP_HOST is empty"
        except ValueError as exc:
            assert "SMTP_HOST must be configured" in str(exc)


def test_development_email_provider_send_reminder_email():
    provider = DevelopmentEmailProvider()
    provider.send_reminder_email(
        to_email="user@example.com",
        display_name="Test User",
        title="Pay bills",
        description="Due tomorrow",
    )


def test_notifications_endpoint_works_with_user_display_name(client, db_session):
    u = User(
        email="notif_user@example.com",
        display_name="Notif User",
        hashed_password=hash_password("Password123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)

    headers = {"Authorization": f"Bearer {create_access_token(user_id=u.id)}"}
    res = client.get("/api/v1/notifications", headers=headers)
    assert res.status_code == 200
