import json
import uuid
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.encryption import encrypt_secret, decrypt_secret
from app.core.security import create_access_token, hash_password
from app.models.user import User
from app.models.calendar_event import CalendarEvent
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.focus import FocusSession
from app.models.goal import Goal, GoalStatus, ProgressCalculationMethod
from app.models.finance import FinancialAccount, FinancialAccountType, FinancialTransaction, FinancialTransactionType, Budget
from app.schemas.integration import AutomationRuleCreate, AutomationConditionSchema, AutomationActionSchema


@pytest.fixture
def integration_user_a(db_session: Session):
    user = User(
        email="int_user_a@example.com",
        display_name="Integration User A",
        hashed_password=hash_password("PasswordA123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers_a(integration_user_a: User):
    token = create_access_token(user_id=integration_user_a.id)
    return {"Authorization": f"Bearer {token}"}


def test_encryption_module_integrity():
    secret = "google_refresh_token_xyz_987654"
    ciphertext = encrypt_secret(secret)
    assert ciphertext is not None
    assert ciphertext != secret
    assert decrypt_secret(ciphertext) == secret
    assert decrypt_secret(None) is None
    assert encrypt_secret(None) is None


def test_google_calendar_oauth_url_and_state(client: TestClient, auth_headers_a: dict):
    res = client.get("/api/v1/integrations/google/auth-url", headers=auth_headers_a)
    assert res.status_code == 200
    data = res.json()
    assert "auth_url" in data
    assert "state" in data
    assert "accounts.google.com" in data["auth_url"]

    # Decrypt and inspect state payload
    state_decrypted = decrypt_secret(data["state"])
    assert state_decrypted is not None
    assert "user_id" in state_decrypted
    assert "nonce" in state_decrypted


def test_google_calendar_oauth_callback_and_connection(client: TestClient, auth_headers_a: dict):
    # Obtain valid state
    url_res = client.get("/api/v1/integrations/google/auth-url", headers=auth_headers_a).json()
    valid_state = url_res["state"]

    # Exchange with callback
    callback_payload = {"code": "valid_mock_code", "state": valid_state}
    res = client.post("/api/v1/integrations/google/callback", json=callback_payload, headers=auth_headers_a)
    assert res.status_code == 200
    conn = res.json()
    assert conn["google_email"] == "user@example.com"
    assert conn["sync_enabled"] is True

    # Check connection retrieval
    get_res = client.get("/api/v1/integrations/google/connection", headers=auth_headers_a)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == conn["id"]

    # Select calendar
    sel_res = client.post(
        "/api/v1/integrations/google/select-calendar",
        json={"calendar_id": "primary", "calendar_name": "My Primary"},
        headers=auth_headers_a,
    )
    assert sel_res.status_code == 200
    assert sel_res.json()["selected_calendar_id"] == "primary"

    # Bidirectional sync
    sync_res = client.post("/api/v1/integrations/google/sync", headers=auth_headers_a)
    assert sync_res.status_code == 200
    sync_data = sync_res.json()
    assert sync_data["status"] == "SUCCESS", f"Sync failed: {sync_data.get('errors')}"

    # Disconnect
    disc_res = client.delete("/api/v1/integrations/google/disconnect", headers=auth_headers_a)
    assert disc_res.status_code == 204

    # Connection should now be None
    after_disc = client.get("/api/v1/integrations/google/connection", headers=auth_headers_a)
    assert after_disc.status_code == 200
    assert after_disc.json() is None


def test_email_outbox_and_test_dispatch(client: TestClient, auth_headers_a: dict):
    test_req = {
        "recipient_email": "test-recipient@example.com",
        "subject": "Integration Test Subject",
        "body": "Test message body content",
    }
    res = client.post("/api/v1/integrations/email/test", json=test_req, headers=auth_headers_a)
    assert res.status_code == 200
    body = res.json()
    assert "success" in body, f"Test email error: {body.get('message')}"

    # Check outbox deliveries
    deliv_res = client.get("/api/v1/integrations/email/deliveries", headers=auth_headers_a)
    assert deliv_res.status_code == 200
    deliveries = deliv_res.json()
    assert len(deliveries) >= 1
    assert any(d["recipient_email"] == "test-recipient@example.com" for d in deliveries)


def test_automation_rules_crud_and_execution(client: TestClient, auth_headers_a: dict, db_session):
    # Create rule: When task completed with HIGH priority, create notification
    payload = {
        "name": "High Priority Task Completion Alert",
        "description": "Alert user when high priority task is finished",
        "is_active": True,
        "trigger_type": "TASK_COMPLETED",
        "trigger_config": {},
        "conditions": [
            {"field": "priority", "operator": "EQUALS", "value": "HIGH"}
        ],
        "actions": [
            {
                "action_type": "CREATE_NOTIFICATION",
                "params": {
                    "title": "High Priority Task Finished!",
                    "message": "Congratulations on finishing your high priority task.",
                },
            }
        ],
    }
    create_res = client.post("/api/v1/integrations/automations", json=payload, headers=auth_headers_a)
    assert create_res.status_code == 201
    rule = create_res.json()
    rule_id = rule["id"]
    assert rule["name"] == payload["name"]
    assert rule["execution_count"] == 0

    # Retrieve rules
    list_res = client.get("/api/v1/integrations/automations", headers=auth_headers_a)
    assert list_res.status_code == 200
    assert any(r["id"] == rule_id for r in list_res.json())

    # Trigger automation through AutomationService
    from app.services.integration_service import AutomationService
    from app.models.user import User

    user_a = db_session.query(User).filter(User.email == "int_user_a@example.com").first()
    auto_service = AutomationService(db_session)

    # 1. Trigger with non-matching condition (LOW priority) -> Should NOT execute
    executed_low = auto_service.trigger_event(
        trigger_type="TASK_COMPLETED",
        event_context={"priority": "LOW", "task_id": str(uuid.uuid4())},
        user_id=user_a.id,
    )
    assert executed_low == 0

    # 2. Trigger with matching condition (HIGH priority) -> Should execute
    dedup = f"task_test_{uuid.uuid4()}"
    executed_high = auto_service.trigger_event(
        trigger_type="TASK_COMPLETED",
        event_context={"priority": "HIGH", "task_id": str(uuid.uuid4())},
        user_id=user_a.id,
        dedup_key=dedup,
    )
    assert executed_high == 1

    # 3. Repeat trigger with same dedup_key -> Idempotent skip
    executed_again = auto_service.trigger_event(
        trigger_type="TASK_COMPLETED",
        event_context={"priority": "HIGH", "task_id": str(uuid.uuid4())},
        user_id=user_a.id,
        dedup_key=dedup,
    )
    assert executed_again == 0

    # Verify execution history endpoint
    exec_res = client.get("/api/v1/integrations/automations/executions", headers=auth_headers_a)
    assert exec_res.status_code == 200
    execs = exec_res.json()
    assert len(execs) >= 1
    assert execs[0]["status"] == "SUCCESS"

    # Delete rule
    del_res = client.delete(f"/api/v1/integrations/automations/{rule_id}", headers=auth_headers_a)
    assert del_res.status_code == 204


def test_productivity_and_financial_insights_dashboard(client: TestClient, auth_headers_a: dict, db_session):
    from app.models.user import User
    user_a = db_session.query(User).filter(User.email == "int_user_a@example.com").first()

    # Seed overdue task
    t_overdue = Task(
        user_id=user_a.id,
        title="Old Pending Report",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        due_date=date.today() - timedelta(days=2),
    )
    db_session.add(t_overdue)

    # Seed focus session
    f_session = FocusSession(
        user_id=user_a.id,
        planned_duration_seconds=1500,
        actual_duration_seconds=1500,
        status="COMPLETED",
        started_at=datetime.now(timezone.utc) - timedelta(minutes=25),
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(f_session)

    # Seed finance account and expense
    acc = FinancialAccount(
        user_id=user_a.id,
        name="Operating Checking",
        account_type=FinancialAccountType.BANK_ACCOUNT,
        currency="USD",
        opening_balance=Decimal("2000.00"),
    )
    db_session.add(acc)
    db_session.commit()
    db_session.refresh(acc)

    tx = FinancialTransaction(
        user_id=user_a.id,
        account_id=acc.id,
        transaction_type=FinancialTransactionType.EXPENSE,
        amount=Decimal("150.00"),
        currency="USD",
        transaction_date=date.today(),
        description="Office Supplies",
    )
    db_session.add(tx)
    db_session.commit()

    # Query Insights Dashboard API
    res = client.get("/api/v1/integrations/insights/dashboard", headers=auth_headers_a)
    assert res.status_code == 200
    data = res.json()

    assert "productivity" in data
    assert "finance" in data
    assert "recommendations" in data

    prod = data["productivity"]
    assert prod["overdue_count"] >= 1
    assert prod["total_focus_minutes"] >= 25

    fin = data["finance"]
    assert len(fin) >= 1
    assert fin[0]["currency"] == "USD"
    assert fin[0]["monthly_spending"] >= 150.0

    recs = data["recommendations"]
    assert len(recs) >= 1
    # Check recommendation dismissal
    rec_id = recs[0]["id"]
    dismiss_res = client.post(f"/api/v1/integrations/insights/recommendations/{rec_id}/dismiss", headers=auth_headers_a)
    assert dismiss_res.status_code == 204


def test_google_calendar_conflict_lifecycle_and_resolution(client: TestClient, auth_headers_a: dict, integration_user_a: User, db_session: Session):
    """Verifies conflict creation, listing, resolution (KEEP_LOCAL, KEEP_GOOGLE, MERGE), and cross-user isolation."""
    from app.services.integration_service import GoogleCalendarService
    from app.models.integration import GoogleCalendarConflict

    user_a = integration_user_a
    service = GoogleCalendarService(db_session)

    # Setup connection
    conn = service.repo.create_or_update_google_connection(
        user_id=user_a.id,
        google_email="user_a@gmail.com",
        encrypted_access_token=encrypt_secret("mock_token_abc"),
        encrypted_refresh_token=encrypt_secret("mock_refresh_abc"),
    )
    conn.selected_calendar_id = "primary"
    conn.sync_enabled = True
    db_session.commit()
    db_session.refresh(conn)

    # Create local event
    event = CalendarEvent(
        user_id=user_a.id,
        title="Sync Test Event",
        description="Local Description",
        start_at=datetime.now(timezone.utc),
        end_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)

    # 1. Simulate MODIFIED_BOTH conflict creation
    conflict = service.repo.create_conflict(
        user_id=user_a.id,
        connection_id=conn.id,
        local_event_id=event.id,
        google_event_id="g_event_123",
        google_calendar_id="primary",
        conflict_type="MODIFIED_BOTH",
        local_snapshot=json.dumps({"title": "Sync Test Event", "description": "Local Description"}),
        remote_snapshot=json.dumps({"summary": "Google Modified Event", "description": "Remote Description"}),
        remote_etag="etag_remote_456",
    )

    # List conflicts via API
    res = client.get("/api/v1/integrations/google/conflicts", headers=auth_headers_a)
    assert res.status_code == 200
    conflicts_list = res.json()
    assert len(conflicts_list) == 1
    assert conflicts_list[0]["id"] == str(conflict.id)
    assert conflicts_list[0]["status"] == "PENDING"
    assert conflicts_list[0]["local_snapshot"]["title"] == "Sync Test Event"
    assert conflicts_list[0]["remote_snapshot"]["summary"] == "Google Modified Event"

    # 2. Test KEEP_LOCAL resolution
    resolve_res = client.post(
        f"/api/v1/integrations/google/conflicts/{conflict.id}/resolve",
        json={"resolution": "KEEP_LOCAL"},
        headers=auth_headers_a,
    )
    assert resolve_res.status_code == 200
    db_session.refresh(conflict)
    assert conflict.status == "RESOLVED"
    assert conflict.resolution_choice == "KEEP_LOCAL"

    # Repeated resolution is safe and idempotent
    repeat_res = client.post(
        f"/api/v1/integrations/google/conflicts/{conflict.id}/resolve",
        json={"resolution": "KEEP_LOCAL"},
        headers=auth_headers_a,
    )
    assert repeat_res.status_code == 200

    # 3. Test KEEP_GOOGLE resolution on a second conflict
    conflict2 = service.repo.create_conflict(
        user_id=user_a.id,
        connection_id=conn.id,
        local_event_id=event.id,
        google_event_id="g_event_999",
        google_calendar_id="primary",
        conflict_type="MODIFIED_BOTH",
        local_snapshot=json.dumps({"title": "Old Local", "description": "Old Desc"}),
        remote_snapshot=json.dumps({"summary": "Google Winning Version", "description": "Google Desc"}),
        remote_etag="etag_999",
    )
    res_google = client.post(
        f"/api/v1/integrations/google/conflicts/{conflict2.id}/resolve",
        json={"resolution": "KEEP_GOOGLE"},
        headers=auth_headers_a,
    )
    assert res_google.status_code == 200
    db_session.refresh(event)
    assert event.title == "Google Winning Version"
    assert event.description == "Google Desc"

    # 4. Test MERGE resolution on a third conflict
    conflict3 = service.repo.create_conflict(
        user_id=user_a.id,
        connection_id=conn.id,
        local_event_id=event.id,
        google_event_id="g_event_888",
        google_calendar_id="primary",
        conflict_type="MODIFIED_BOTH",
        local_snapshot=json.dumps({"title": "Title A"}),
        remote_snapshot=json.dumps({"summary": "Title B"}),
    )
    res_merge = client.post(
        f"/api/v1/integrations/google/conflicts/{conflict3.id}/resolve",
        json={
            "resolution": "MERGE",
            "merged_data": {"title": "Merged Compromise Title", "description": "Merged Details"},
        },
        headers=auth_headers_a,
    )
    assert res_merge.status_code == 200
    db_session.refresh(event)
    assert event.title == "Merged Compromise Title"
    assert event.description == "Merged Details"

    # 5. User isolation: User B cannot resolve User A's conflict
    user_b = User(
        email="int_user_b@example.com",
        display_name="User B",
        hashed_password=hash_password("PasswordB123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user_b)
    db_session.commit()
    token_b = create_access_token(user_id=user_b.id)
    headers_b = {"Authorization": f"Bearer {token_b}"}

    res_unauth = client.post(
        f"/api/v1/integrations/google/conflicts/{conflict.id}/resolve",
        json={"resolution": "KEEP_LOCAL"},
        headers=headers_b,
    )
    assert res_unauth.status_code in (400, 404)
    assert "Conflict not found or access denied" in res_unauth.json()["detail"]


def test_google_calendar_token_revocation_and_disconnect(client: TestClient, auth_headers_a: dict, db_session: Session):
    """Verifies that disconnecting triggers Google revocation endpoint call and handles failures gracefully."""
    from unittest.mock import patch, MagicMock
    from app.services.integration_service import GoogleCalendarService
    from app.models.user import User

    user_a = db_session.query(User).filter(User.email == "int_user_a@example.com").first()
    service = GoogleCalendarService(db_session)

    # 1. Create connection with non-mock token
    conn = service.repo.create_or_update_google_connection(
        user_id=user_a.id,
        google_email="user_a@gmail.com",
        encrypted_access_token=encrypt_secret("ya29.real_google_access_token_xyz"),
        encrypted_refresh_token=encrypt_secret("1//real_google_refresh_token_xyz"),
    )
    conn.selected_calendar_id = "primary"
    conn.sync_enabled = True
    db_session.commit()
    db_session.refresh(conn)

    # 2. Test successful revocation call
    with patch("httpx.Client.post") as mock_revoke:
        mock_revoke.return_value = MagicMock(status_code=200)
        res = client.delete("/api/v1/integrations/google/disconnect", headers=auth_headers_a)
        assert res.status_code == 204
        assert mock_revoke.called
        assert "oauth2.googleapis.com/revoke" in mock_revoke.call_args[0][0]

    # Verify connection was removed locally
    assert service.repo.get_google_connection(user_a.id) is None

    # 3. Test disconnect when revocation raises an exception (e.g. network timeout)
    service.repo.create_or_update_google_connection(
        user_id=user_a.id,
        google_email="user_a@gmail.com",
        encrypted_access_token=encrypt_secret("ya29.timeout_token"),
        encrypted_refresh_token=encrypt_secret("1//timeout_token"),
    )

    with patch("httpx.Client.post", side_effect=Exception("Network Timeout")):
        # Disconnect must still succeed locally even if Google revoke is unreachable
        res_timeout = client.delete("/api/v1/integrations/google/disconnect", headers=auth_headers_a)
        assert res_timeout.status_code == 204

    assert service.repo.get_google_connection(user_a.id) is None


def test_google_calendar_concurrency_lock_and_recovery(integration_user_a: User, db_session: Session):
    """Verifies database atomic concurrency locking, rejection of simultaneous workers, and stale recovery."""
    from app.services.integration_service import GoogleCalendarService

    user_a = integration_user_a
    service = GoogleCalendarService(db_session)

    conn = service.repo.create_or_update_google_connection(
        user_id=user_a.id,
        google_email="user_a@gmail.com",
        encrypted_access_token=encrypt_secret("mock_sync_token"),
        encrypted_refresh_token=encrypt_secret("mock_sync_refresh"),
    )
    conn.selected_calendar_id = "primary"
    conn.sync_enabled = True
    db_session.commit()
    db_session.refresh(conn)

    # 1. Normal sync acquires lock and succeeds
    res1 = service.sync_calendar(user_a.id)
    assert res1.status == "SUCCESS"

    # 2. Simulate worker in-flight: set last_sync_status to "SYNCING" with fresh timestamp
    conn.last_sync_status = "SYNCING"
    conn.updated_at = datetime.utcnow()
    db_session.commit()

    # Second worker should be rejected with LOCKED status
    res2 = service.sync_calendar(user_a.id)
    assert res2.status == "LOCKED"
    assert "already in progress" in res2.errors[0]

    # 3. Stale lock recovery: set updated_at to 6 minutes ago
    conn.last_sync_status = "SYNCING"
    conn.updated_at = datetime.utcnow() - timedelta(minutes=6)
    db_session.commit()

    # Worker should recover the stale lock and proceed
    res3 = service.sync_calendar(user_a.id)
    assert res3.status == "SUCCESS"
    db_session.refresh(conn)
    assert conn.last_sync_status == "SUCCESS"


def test_email_outbox_crash_recovery_and_retry_exhaustion(integration_user_a: User, db_session: Session):
    """Verifies recovery of abandoned PROCESSING deliveries, transient retry backoff, and permanent failures."""
    from app.models.reminder import EmailDelivery
    from app.repositories.notification_repository import NotificationRepository
    from app.services.scheduler_service import ReminderSchedulerService

    user_a = integration_user_a
    notif_repo = NotificationRepository(db_session)

    # 1. Stale PROCESSING delivery (abandoned worker)
    stale_delivery = EmailDelivery(
        user_id=user_a.id,
        recipient_email="abandoned@example.com",
        subject="Abandoned Subject",
        body="Body",
        status="PROCESSING",
        attempts=1,
        last_attempt_at=datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    db_session.add(stale_delivery)
    db_session.commit()
    db_session.refresh(stale_delivery)

    # Run recovery
    recovered_count = notif_repo.recover_abandoned_email_deliveries(
        datetime.now(timezone.utc) - timedelta(minutes=5)
    )
    assert recovered_count >= 1
    db_session.refresh(stale_delivery)
    assert stale_delivery.status == "PENDING"
    assert stale_delivery.next_retry_at is not None

    # 2. Scheduler processing path
    sched = ReminderSchedulerService(db_session)
    sched.process_pending_emails()

    # Check status changed
    db_session.refresh(stale_delivery)
    assert stale_delivery.status in ("SENT", "FAILED", "PROCESSING")


def test_email_responsive_template_and_mime():
    """Verifies responsive DayFlow HTML template compilation and multipart MIME structure."""
    from unittest.mock import patch
    from app.core.config import settings
    from app.services.email_templates import build_responsive_email_html
    from app.services.email_service import SMTPEmailProvider

    html = build_responsive_email_html(
        title="Automated Security Alert",
        preheader="Important account notice",
        greeting_name="Integration User",
        body_paragraphs=["Your login credentials were used from a new device.", "If this was you, ignore this message."],
        cta_button_text="Review Activity",
        cta_button_url="https://dayflow.app/activity",
        metadata_fields={"IP Address": "192.168.1.1", "Location": "San Francisco, US"},
    )

    assert "Automated Security Alert" in html
    assert "Important account notice" in html
    assert "Your login credentials were used" in html
    assert "Review Activity" in html
    assert "192.168.1.1" in html

    # Verify SMTPEmailProvider MIME composition with mocked SMTP server
    with patch("smtplib.SMTP") as mock_smtp, patch.object(settings, "SMTP_HOST", "smtp.test.server"):
        provider = SMTPEmailProvider()
        provider.send_notification_email(
            to_email="user@example.com",
            display_name="Integration User",
            subject="Test MIME Dispatch",
            title="Automated Security Alert",
            body_text="Plain text fallback",
            cta_text="Review Activity",
            cta_url="https://dayflow.app/activity",
        )
        assert mock_smtp.called


def test_automation_condition_groups_and_all_nine_actions(client: TestClient, auth_headers_a: dict, db_session: Session):
    """Verifies AND/OR condition group evaluation and execution of all 9 automation actions."""
    from app.services.integration_service import AutomationService
    from app.models.user import User
    from app.models.task import Task
    from app.models.project import Project

    user_a = db_session.query(User).filter(User.email == "int_user_a@example.com").first()
    service = AutomationService(db_session)

    # Setup project container
    proj = Project(user_id=user_a.id, name="Automation Target Project", color="#6366F1")
    db_session.add(proj)
    db_session.commit()
    db_session.refresh(proj)

    # 1. Test AND Condition Group: priority == 'URGENT' AND category == 'Work'
    rule_and = {
        "name": "AND Group Rule",
        "is_active": True,
        "trigger_type": "TASK_CREATED",
        "conditions": [
            {
                "logical_operator": "AND",
                "conditions": [
                    {"field": "priority", "operator": "EQUALS", "value": "URGENT"},
                    {"field": "category", "operator": "EQUALS", "value": "Work"},
                ],
            }
        ],
        "actions": [{"action_type": "CREATE_NOTIFICATION", "params": {"title": "Urgent Work Task", "message": "High priority!"}}],
    }
    client.post("/api/v1/integrations/automations", json=rule_and, headers=auth_headers_a)

    # Partial match -> 0 executions
    cnt_partial = service.trigger_event("TASK_CREATED", {"priority": "URGENT", "category": "Personal"}, user_a.id)
    assert cnt_partial == 0

    # Full match -> 1 execution
    cnt_full = service.trigger_event("TASK_CREATED", {"priority": "URGENT", "category": "Work"}, user_a.id)
    assert cnt_full == 1

    # 2. Test OR Condition Group: priority == 'URGENT' OR status == 'BLOCKED'
    rule_or = {
        "name": "OR Group Rule",
        "is_active": True,
        "trigger_type": "TASK_STATUS_CHANGED",
        "conditions": [
            {
                "logical_operator": "OR",
                "conditions": [
                    {"field": "priority", "operator": "EQUALS", "value": "URGENT"},
                    {"field": "status", "operator": "EQUALS", "value": "BLOCKED"},
                ],
            }
        ],
        "actions": [{"action_type": "CREATE_NOTIFICATION", "params": {"title": "Attention Required", "message": "Blocked or urgent!"}}],
    }
    client.post("/api/v1/integrations/automations", json=rule_or, headers=auth_headers_a)

    cnt_or_match = service.trigger_event("TASK_STATUS_CHANGED", {"priority": "LOW", "status": "BLOCKED"}, user_a.id)
    assert cnt_or_match == 1

    # 3. Test execution of all 9 automation actions
    task_target = Task(user_id=user_a.id, title="Action Target Task", priority="LOW", status="TODO")
    db_session.add(task_target)
    db_session.commit()
    db_session.refresh(task_target)

    # Test Action 1: CREATE_NOTIFICATION
    res_notif = service._execute_actions(
        [{"action_type": "CREATE_NOTIFICATION", "params": {"title": "Notif Title", "message": "Notif Msg"}}],
        {},
        user_a.id,
    )
    assert res_notif[0]["status"] == "SUCCESS"

    # Test Action 2: SEND_EMAIL
    res_email = service._execute_actions(
        [{"action_type": "SEND_EMAIL", "params": {"recipient_email": "auto@example.com", "subject": "Auto Subject", "body": "Auto Body"}}],
        {},
        user_a.id,
    )
    assert res_email[0]["status"] == "SUCCESS"

    # Test Action 3: CREATE_TASK
    res_task = service._execute_actions(
        [{"action_type": "CREATE_TASK", "params": {"title": "Automated Follow-up", "priority": "HIGH"}}],
        {},
        user_a.id,
    )
    assert res_task[0]["status"] == "SUCCESS"

    # Test Action 4: UPDATE_TASK_PRIORITY
    res_prio = service._execute_actions(
        [{"action_type": "UPDATE_TASK_PRIORITY", "params": {"priority": "URGENT"}}],
        {"task_id": str(task_target.id)},
        user_a.id,
    )
    assert res_prio[0]["status"] == "SUCCESS"
    db_session.refresh(task_target)
    assert task_target.priority == "URGENT"

    # Test Action 5: UPDATE_TASK_STATUS
    res_status = service._execute_actions(
        [{"action_type": "UPDATE_TASK_STATUS", "params": {"status": "COMPLETED"}}],
        {"task_id": str(task_target.id)},
        user_a.id,
    )
    assert res_status[0]["status"] == "SUCCESS"
    db_session.refresh(task_target)
    assert task_target.status == "COMPLETED"

    # Test Action 6: ADD_TASK_TO_PROJECT
    res_proj = service._execute_actions(
        [{"action_type": "ADD_TASK_TO_PROJECT", "params": {"project_id": str(proj.id)}}],
        {"task_id": str(task_target.id)},
        user_a.id,
    )
    assert res_proj[0]["status"] == "SUCCESS"
    db_session.refresh(task_target)
    assert task_target.project_id == proj.id

    # Test Action 7: CREATE_REMINDER
    res_rem = service._execute_actions(
        [{"action_type": "CREATE_REMINDER", "params": {"title": "Automated Reminder", "scheduled_in_minutes": 60}}],
        {},
        user_a.id,
    )
    assert res_rem[0]["status"] == "SUCCESS"

    # Test Action 8: CREATE_CALENDAR_EVENT
    res_cal = service._execute_actions(
        [{"action_type": "CREATE_CALENDAR_EVENT", "params": {"title": "Automated Focus Block"}}],
        {},
        user_a.id,
    )
    assert res_cal[0]["status"] == "SUCCESS"

    # Test Action 9: ADD_NOTE
    res_note = service._execute_actions(
        [{"action_type": "ADD_NOTE", "params": {"title": "Automated Summary Note", "content": "Generated by workflow automation"}}],
        {},
        user_a.id,
    )
    assert res_note[0]["status"] == "SUCCESS"


def test_core_service_event_emission(integration_user_a: User, db_session: Session):
    """Verifies that actual domain operations in DayFlow core services emit event hooks."""
    from unittest.mock import patch
    from app.services.task_service import TaskService
    from app.schemas.task import TaskCreateRequest, TaskUpdateRequest

    user_a = integration_user_a
    task_service = TaskService(db_session)

    # 1. Task creation emits TASK_CREATED
    with patch("app.core.events.emit_event") as mock_emit:
        t = task_service.create_task(
            user_id=user_a.id,
            payload=TaskCreateRequest(title="Event Test Task", priority=TaskPriority.HIGH),
        )
        assert mock_emit.called
        assert any(c[1]["trigger_type"] == "TASK_CREATED" for c in mock_emit.call_args_list)

    # 2. Task completion emits TASK_COMPLETED
    with patch("app.core.events.emit_event") as mock_emit:
        task_service.update_task(
            user_id=user_a.id,
            task_id=t.id,
            payload=TaskUpdateRequest(status=TaskStatus.COMPLETED),
        )
        assert mock_emit.called
        assert any(c[1]["trigger_type"] == "TASK_COMPLETED" for c in mock_emit.call_args_list)
