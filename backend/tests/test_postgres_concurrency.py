"""Dedicated PostgreSQL 18 Concurrency Verification Suite for Stage 5.

Guarantees:
- Connects EXCLUSIVELY to PostgreSQL 18 `dayflow_concurrency_test`.
- Refuses to run if connected to SQLite, development database, or any other database.
- Tests multi-session atomic conditional UPDATE for Google Calendar sync locking.
- Tests multi-session FOR UPDATE SKIP LOCKED for email outbox processing.
- Uses separate database transactions/sessions.
"""

import os
import uuid
import threading
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import create_engine, text, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.encryption import encrypt_secret
from app.core.security import hash_password
from app.models.user import User
from app.models.integration import GoogleCalendarConnection
from app.models.reminder import EmailDelivery
from app.services.integration_service import GoogleCalendarService
from app.repositories.notification_repository import NotificationRepository


def get_pg_concurrency_test_url() -> str:
    # Build URL strictly targeted to dayflow_concurrency_test
    # Uses user/pass/host/port from existing settings but forces datname=dayflow_concurrency_test
    base_url = settings.DATABASE_URL
    prefix = base_url.rsplit("/", 1)[0]
    return f"{prefix}/dayflow_concurrency_test"


@pytest.fixture(scope="module")
def pg_engine():
    test_url = get_pg_concurrency_test_url()
    engine = create_engine(test_url, pool_pre_ping=True)

    # 1. Safety verification
    with engine.connect() as conn:
        server_version = conn.execute(text("SELECT version();")).scalar()
        db_name = conn.execute(text("SELECT current_database();")).scalar()

    assert "PostgreSQL 18" in server_version, f"Expected PostgreSQL 18, got: {server_version}"
    assert db_name == "dayflow_concurrency_test", f"Safety violation: Connected to {db_name} instead of dayflow_concurrency_test"

    yield engine
    engine.dispose()


@pytest.fixture
def pg_session_factory(pg_engine):
    return sessionmaker(bind=pg_engine, autoflush=False, autocommit=False)


def test_postgres_18_google_calendar_concurrency(pg_engine, pg_session_factory):
    """Verifies atomic conditional update and rejection of competing worker on PostgreSQL 18 across independent sessions."""
    Session1 = pg_session_factory()
    Session2 = pg_session_factory()

    try:
        # Create test user
        user_id = uuid.uuid4()
        user = User(
            id=user_id,
            email=f"pg_conc_user_{uuid.uuid4().hex[:8]}@example.com",
            display_name="PG Concurrency User",
            hashed_password=hash_password("Pass123!"),
            is_active=True,
        )
        Session1.add(user)

        conn_id = uuid.uuid4()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        conn = GoogleCalendarConnection(
            id=conn_id,
            user_id=user_id,
            google_email="pg_user@gmail.com",
            encrypted_access_token=encrypt_secret("mock_pg_access"),
            encrypted_refresh_token=encrypt_secret("mock_pg_refresh"),
            selected_calendar_id="primary",
            sync_enabled=True,
            last_sync_status="IDLE",
            updated_at=now,
        )
        Session1.add(conn)
        Session1.commit()

        service1 = GoogleCalendarService(Session1)
        service2 = GoogleCalendarService(Session2)

        # -------------------------------------------------------------
        # Scenario A: Worker 1 acquires lock
        # -------------------------------------------------------------
        # Inspect raw SQL behavior
        res1 = service1.sync_calendar(user_id)
        assert res1.status == "SUCCESS", f"Worker 1 failed to acquire lock: {res1.errors}"

        # Verify database record updated in PostgreSQL
        with pg_engine.connect() as test_conn:
            status, updated_at = test_conn.execute(
                text("SELECT last_sync_status, updated_at FROM google_calendar_connections WHERE id = :id"),
                {"id": conn_id},
            ).fetchone()
            assert status == "SUCCESS"

        # -------------------------------------------------------------
        # Scenario B: Worker 1 actively holds lock, Worker 2 competing
        # -------------------------------------------------------------
        # Place connection in active SYNCING state by Worker 1 in Session 1
        with pg_engine.connect() as test_conn:
            test_conn.execute(
                text("UPDATE google_calendar_connections SET last_sync_status = 'SYNCING', updated_at = NOW() WHERE id = :id"),
                {"id": conn_id},
            )
            test_conn.commit()

        # Worker 2 attempts sync in independent Session 2
        res2 = service2.sync_calendar(user_id)
        assert res2.status == "LOCKED", f"Worker 2 should have been rejected as LOCKED, got {res2.status}"
        assert any("Synchronization already in progress by another worker" in err for err in res2.errors)

        # -------------------------------------------------------------
        # Scenario C: Stale lock recovery on PostgreSQL 18
        # -------------------------------------------------------------
        # Set updated_at to 6 minutes ago (older than 5 minute threshold)
        with pg_engine.connect() as test_conn:
            test_conn.execute(
                text("UPDATE google_calendar_connections SET last_sync_status = 'SYNCING', updated_at = NOW() - INTERVAL '6 minutes' WHERE id = :id"),
                {"id": conn_id},
            )
            test_conn.commit()

        # Worker 2 attempts sync in Session 2: Should reclaim stale lock atomically and succeed
        res3 = service2.sync_calendar(user_id)
        assert res3.status == "SUCCESS", f"Stale lock recovery failed: {res3.errors}"

        with pg_engine.connect() as test_conn:
            final_status = test_conn.execute(
                text("SELECT last_sync_status FROM google_calendar_connections WHERE id = :id"),
                {"id": conn_id},
            ).scalar()
            assert final_status == "SUCCESS"

    finally:
        Session1.close()
        Session2.close()


def test_postgres_18_email_outbox_skip_locked(pg_engine, pg_session_factory):
    """Verifies that PostgreSQL 18 FOR UPDATE SKIP LOCKED prevents two workers from claiming the same email delivery."""
    SessionSetup = pg_session_factory()
    SessionWorker1 = pg_session_factory()
    SessionWorker2 = pg_session_factory()

    try:
        user_id = uuid.uuid4()
        user = User(
            id=user_id,
            email=f"pg_email_user_{uuid.uuid4().hex[:8]}@example.com",
            display_name="PG Email User",
            hashed_password=hash_password("Pass123!"),
            is_active=True,
        )
        SessionSetup.add(user)

        # Insert 4 pending deliveries
        now = datetime.now(timezone.utc)
        delivery_ids = []
        for i in range(4):
            d_id = uuid.uuid4()
            delivery = EmailDelivery(
                id=d_id,
                user_id=user_id,
                recipient_email=f"recipient_{i}@example.com",
                subject=f"Concurrent Test {i}",
                body=f"Body {i}",
                status="PENDING",
                attempts=0,
                next_retry_at=now - timedelta(minutes=1),
            )
            SessionSetup.add(delivery)
            delivery_ids.append(d_id)

        SessionSetup.commit()

        # Worker 1 repository on SessionWorker1
        repo1 = NotificationRepository(SessionWorker1)
        # Worker 2 repository on SessionWorker2
        repo2 = NotificationRepository(SessionWorker2)

        # Worker 1 claims up to 2 items WITH row lock inside its transaction
        w1_claimed = repo1.get_pending_email_deliveries(current_time=now, limit=2, lock=True)
        assert len(w1_claimed) == 2
        w1_ids = {d.id for d in w1_claimed}

        # Concurrently, while Worker 1 transaction has NOT committed, Worker 2 attempts to claim
        # Because lock=True uses `with_for_update(skip_locked=True)`, Worker 2 MUST skip Worker 1's locked rows
        w2_claimed = repo2.get_pending_email_deliveries(current_time=now, limit=2, lock=True)
        assert len(w2_claimed) == 2
        w2_ids = {d.id for d in w2_claimed}

        # Guarantee zero collision / disjoint claimed sets
        intersection = w1_ids.intersection(w2_ids)
        assert len(intersection) == 0, f"Collision detected between workers! Overlapping IDs: {intersection}"

        # Complete Worker 1 processing and commit
        for d in w1_claimed:
            d.status = "PROCESSING"
        SessionWorker1.commit()

        # Complete Worker 2 processing and commit
        for d in w2_claimed:
            d.status = "PROCESSING"
        SessionWorker2.commit()

        # Verify all 4 rows in PostgreSQL are now PROCESSING with exactly 2 claimed per worker
        with pg_engine.connect() as test_conn:
            rows = test_conn.execute(
                text("SELECT id, status FROM email_deliveries WHERE user_id = :uid"),
                {"uid": user_id},
            ).fetchall()
            assert len(rows) == 4
            assert all(r[1] == "PROCESSING" for r in rows)

    finally:
        SessionSetup.close()
        SessionWorker1.close()
        SessionWorker2.close()


def test_postgres_18_shared_rate_limiting_concurrency(pg_engine, pg_session_factory):
    """
    Verifies that simultaneous concurrent requests from multiple independent sessions/workers
    atomically update the shared PostgreSQL rate limit counters without lost updates or race conditions.
    """
    from app.models.rate_limit import RateLimitScope
    from app.repositories.rate_limit_repository import RateLimitRepository

    target_email = f"conc_rate_limit_{uuid.uuid4().hex[:8]}@example.com"
    max_requests = 10
    window_minutes = 15

    # Run 20 concurrent attempts across 4 independent threads
    num_threads = 4
    attempts_per_thread = 5  # Total 20 requests against limit of 10
    results = []
    results_lock = threading.Lock()

    def worker_attempt(worker_id: int):
        for _ in range(attempts_per_thread):
            session = pg_session_factory()
            try:
                repo = RateLimitRepository(session)
                allowed, count, retry_after = repo.check_and_increment(
                    action="login_attempt",
                    scope=RateLimitScope.EMAIL,
                    raw_identifier=target_email,
                    max_requests=max_requests,
                    window_minutes=window_minutes,
                )
                session.commit()
                with results_lock:
                    results.append((allowed, count))
            except Exception as e:
                session.rollback()
                with results_lock:
                    results.append((False, str(e)))
            finally:
                session.close()

    threads = [threading.Thread(target=worker_attempt, args=(i,)) for i in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # Total attempts must equal 20
    assert len(results) == 20

    # Exactly max_requests (10) must be allowed=True, and 10 must be allowed=False
    allowed_count = sum(1 for r in results if r[0] is True)
    denied_count = sum(1 for r in results if r[0] is False)

    assert allowed_count == max_requests, f"Expected exactly {max_requests} allowed, got {allowed_count}"
    assert denied_count == 10, f"Expected exactly 10 denied, got {denied_count}"

    # Verify final counter in PostgreSQL equals max_requests
    with pg_engine.connect() as test_conn:
        repo = RateLimitRepository(pg_session_factory())
        ident_hash = repo.hash_identifier(target_email)
        row = test_conn.execute(
            text("SELECT request_count FROM rate_limit_records WHERE action = 'login_attempt' AND identifier_hash = :h"),
            {"h": ident_hash},
        ).fetchone()
        assert row is not None
        assert row[0] == max_requests


def test_postgres_18_automation_dedup_concurrency(pg_engine, pg_session_factory):
    """
    Verifies that simultaneous concurrent worker threads attempting to claim the same
    (rule_id, dedup_key) on PostgreSQL 18 result in exactly ONE worker succeeding
    and all competing workers gracefully receiving None (without unhandled database errors).
    """
    from app.models.integration import AutomationRule, AutomationExecution
    from app.repositories.integration_repository import IntegrationRepository

    user_id = uuid.uuid4()
    rule_id = uuid.uuid4()

    # Setup rule in DB
    with pg_session_factory() as session:
        user = User(
            id=user_id,
            email=f"pg_auto_user_{uuid.uuid4().hex[:8]}@example.com",
            display_name="PG Auto User",
            hashed_password=hash_password("Pass123!"),
            is_active=True,
        )
        session.add(user)
        rule = AutomationRule(
            id=rule_id,
            user_id=user_id,
            name="Concurrent Rule",
            trigger_type="CONCURRENT_EVENT",
            trigger_config="{}",
            conditions="[]",
            actions="[]",
            is_active=True,
        )
        session.add(rule)
        session.commit()

    dedup = f"conc_auto:{uuid.uuid4()}"
    num_threads = 4
    results = []
    lock = threading.Lock()

    def worker_claim(worker_idx: int):
        with pg_session_factory() as session:
            repo = IntegrationRepository(session)
            claimed = repo.claim_automation_execution(rule_id, user_id, "CONCURRENT_EVENT", dedup)
            if claimed is not None:
                session.commit()
                with lock:
                    results.append((worker_idx, True, claimed.id))
            else:
                with lock:
                    results.append((worker_idx, False, None))

    threads = [threading.Thread(target=worker_claim, args=(i,)) for i in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # Exactly 1 worker succeeded, 3 failed gracefully
    success_count = sum(1 for r in results if r[1] is True)
    failure_count = sum(1 for r in results if r[1] is False)
    assert success_count == 1, f"Expected 1 winner, got {success_count}: {results}"
    assert failure_count == num_threads - 1

    # Verify exactly 1 execution record exists in PostgreSQL
    with pg_engine.connect() as test_conn:
        count = test_conn.execute(
            text("SELECT count(1) FROM automation_executions WHERE rule_id = :rid AND dedup_key = :k"),
            {"rid": rule_id, "k": dedup},
        ).scalar()
        assert count == 1


def test_postgres_18_notification_and_email_idempotent_concurrency(pg_engine, pg_session_factory):
    """
    Verifies that simultaneous concurrent worker threads attempting to create the identical
    notification and email delivery on PostgreSQL 18 result in exactly ONE notification and
    ONE email delivery record created, with all other workers gracefully suppressed.
    """
    from app.models.reminder import Notification, EmailDelivery
    from app.repositories.notification_repository import NotificationRepository

    user_id = uuid.uuid4()
    with pg_session_factory() as session:
        user = User(
            id=user_id,
            email=f"pg_notif_user_{uuid.uuid4().hex[:8]}@example.com",
            display_name="PG Notif User",
            hashed_password=hash_password("Pass123!"),
            is_active=True,
        )
        session.add(user)
        session.commit()

    dedup = f"goal:conc_test:{uuid.uuid4()}:OVERDUE"
    num_threads = 4
    results = []
    lock = threading.Lock()

    def worker_notify(worker_idx: int):
        with pg_session_factory() as session:
            repo = NotificationRepository(session)
            notif = Notification(
                user_id=user_id,
                title="Goal Overdue",
                message="Your goal is overdue",
                type="GOAL_OVERDUE",
                dedup_key=dedup,
            )
            email = EmailDelivery(
                user_id=user_id,
                recipient_email=f"user_{worker_idx}@example.com",
                subject="Alert",
                body="Details",
                status="PENDING",
            )
            c_notif, c_email = repo.create_idempotent_notification(notif, email)
            if c_notif is not None:
                session.commit()
                with lock:
                    results.append((worker_idx, True, c_notif.id, c_email.id))
            else:
                with lock:
                    results.append((worker_idx, False, None, None))

    threads = [threading.Thread(target=worker_notify, args=(i,)) for i in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    success_count = sum(1 for r in results if r[1] is True)
    failure_count = sum(1 for r in results if r[1] is False)
    assert success_count == 1, f"Expected 1 winner, got {success_count}: {results}"
    assert failure_count == num_threads - 1

    # Verify exactly 1 notification and 1 email delivery exist in PostgreSQL
    with pg_engine.connect() as test_conn:
        notif_count = test_conn.execute(
            text("SELECT count(1) FROM notifications WHERE user_id = :uid AND dedup_key = :k"),
            {"uid": user_id, "k": dedup},
        ).scalar()
        email_count = test_conn.execute(
            text("SELECT count(1) FROM email_deliveries WHERE user_id = :uid"),
            {"uid": user_id},
        ).scalar()
        assert notif_count == 1
        assert email_count == 1
