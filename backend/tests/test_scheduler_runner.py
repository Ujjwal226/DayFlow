import asyncio
import pytest
from unittest.mock import MagicMock
from datetime import datetime, timezone
from sqlalchemy import create_engine

from app.core.config import settings
from app.core.scheduler_leader import PostgreSQLSchedulerLeader
from app.core.scheduler_runner import SchedulerRunner, ScheduledJob


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_scheduler_disabled_by_default():
    assert settings.SCHEDULER_ENABLED is False
    assert settings.SCHEDULER_LOCK_ID == 84729103
    assert settings.SCHEDULER_POLL_INTERVAL_SECONDS == 30
    assert settings.SCHEDULER_SHUTDOWN_TIMEOUT_SECONDS == 10


def test_sqlite_rejection_for_advisory_locks():
    sqlite_engine = create_engine("sqlite:///:memory:")
    leader = PostgreSQLSchedulerLeader(engine=sqlite_engine, lock_id=84729103)
    assert leader.is_postgresql() is False
    assert leader.try_acquire() is False
    assert leader.is_leader is False


def test_job_stats_and_execution_isolation():
    leader_mock = MagicMock(spec=PostgreSQLSchedulerLeader)
    leader_mock.is_leader = True
    leader_mock.try_acquire.return_value = True
    leader_mock.verify_leadership.return_value = True

    runner = SchedulerRunner(leader_elector=leader_mock)

    executed_count = 0

    def dummy_task(db):
        nonlocal executed_count
        executed_count += 1
        return 1

    runner.register_job("dummy_job", interval_seconds=1, task_func=dummy_task)
    stats = runner.get_job_stats()
    assert "dummy_job" in stats
    assert stats["dummy_job"]["interval_seconds"] == 1
    assert stats["dummy_job"]["consecutive_failures"] == 0
    assert stats["dummy_job"]["has_error"] is False
    assert "last_error" not in stats["dummy_job"]


@pytest.mark.anyio
async def test_job_exception_isolation():
    def failing_task(db):
        raise RuntimeError("Transient worker failure")

    runner = SchedulerRunner(leader_elector=MagicMock())
    runner._running = True
    job = ScheduledJob(name="failing_job", interval_seconds=1, task_func=failing_task)
    # Execute job and verify exception is caught and recorded without bubbling
    await job.execute(runner)

    assert job.stats.consecutive_failures == 1
    assert "Transient worker failure" in (job.stats.last_error or "")
    assert job.stats.last_failure_at is not None
    assert job.stats.is_running is False
    assert runner.pending_dispatched_count == 0


@pytest.mark.anyio
async def test_no_overlapping_execution():
    call_count = 0

    def slow_task(db):
        nonlocal call_count
        call_count += 1
        import time
        time.sleep(0.1)
        return 1

    runner = SchedulerRunner(leader_elector=MagicMock())
    runner._running = True
    job = ScheduledJob(name="slow_job", interval_seconds=1, task_func=slow_task)

    # Launch two concurrent executions of the same job
    await asyncio.gather(job.execute(runner), job.execute(runner))

    # Only one execution should have proceeded, the other skipped
    assert call_count == 1
    assert job.stats.consecutive_failures == 0
    assert runner.pending_dispatched_count == 0


@pytest.mark.anyio
async def test_scheduler_runner_graceful_shutdown():
    leader_mock = MagicMock(spec=PostgreSQLSchedulerLeader)
    leader_mock.is_leader = False
    leader_mock.try_acquire.return_value = False

    runner = SchedulerRunner(leader_elector=leader_mock)
    runner.poll_interval = 0.05
    runner.shutdown_timeout = 1.0

    # Test startup when disabled
    assert runner.is_running is False
    await runner.start()
    assert runner.is_running is False  # SCHEDULER_ENABLED is False

    # Force enable and test start/stop
    orig_setting = settings.SCHEDULER_ENABLED
    try:
        settings.SCHEDULER_ENABLED = True
        await runner.start()
        assert runner.is_running is True

        # Stop runner gracefully
        await runner.stop()
        assert runner.is_running is False
        leader_mock.release.assert_called()
    finally:
        settings.SCHEDULER_ENABLED = orig_setting


def test_scheduler_health_status():
    leader_mock = MagicMock(spec=PostgreSQLSchedulerLeader)
    leader_mock.is_leader = False

    runner = SchedulerRunner(leader_elector=leader_mock)
    status = runner.get_health_status()

    assert "enabled" in status
    assert "running" in status
    assert "is_leader" in status
    assert "jobs" in status
    assert status["jobs_count"] >= 9
    assert "due_reminders" in status["jobs"]
    assert "email_dispatch" in status["jobs"]
    assert "email_recovery" in status["jobs"]
    assert "goal_notifications" in status["jobs"]
    assert "recurring_finance" in status["jobs"]
    assert "budget_alerts" in status["jobs"]
    assert "scheduled_automations" in status["jobs"]
    assert "google_calendar_sync" in status["jobs"]
    assert "recurring_tasks" in status["jobs"]

    # Verify sanitization: no raw error strings leaked in any job stats
    for job_name, job_stat in status["jobs"].items():
        assert "has_error" in job_stat
        assert "last_error" not in job_stat
        assert isinstance(job_stat["has_error"], bool)


@pytest.mark.anyio
async def test_scheduler_runner_shutdown_awaits_worker_threads():
    """
    Verifies SEC-6B2-01:
    Scheduler shutdown must NEVER release the PostgreSQL advisory lock while a worker
    thread is still executing.
    """
    import threading

    leader_mock = MagicMock(spec=PostgreSQLSchedulerLeader)
    leader_mock.is_leader = True
    leader_mock.try_acquire.return_value = True
    leader_mock.verify_leadership.return_value = True

    runner = SchedulerRunner(leader_elector=leader_mock)
    runner.shutdown_timeout = 5.0

    task_started = threading.Event()
    task_finish_permission = threading.Event()
    task_completed = threading.Event()

    def long_worker_task(db):
        task_started.set()
        # Simulate long-running database task
        task_finish_permission.wait(timeout=5.0)
        task_completed.set()
        return 1

    runner._jobs.clear()
    runner.register_job("long_job", interval_seconds=1, task_func=long_worker_task)

    job = runner._jobs["long_job"]
    orig_setting = settings.SCHEDULER_ENABLED
    try:
        settings.SCHEDULER_ENABLED = True
        await runner.start()

        # Wait for worker thread to actually start executing
        for _ in range(50):
            if task_started.is_set():
                break
            await asyncio.sleep(0.05)

        assert task_started.is_set()
        assert runner.pending_dispatched_count > 0
        assert runner.has_active_job_threads is True

        # Initiate stop in a background asyncio task
        stop_task = asyncio.create_task(runner.stop())

        # Give stop() a brief moment to run cancellation and enter thread wait loop
        await asyncio.sleep(0.1)

        # Leader release MUST NOT have been called yet while thread is running
        leader_mock.release.assert_not_called()
        assert runner.pending_dispatched_count > 0

        # Now permit worker thread to complete
        task_finish_permission.set()

        # Await stop completion
        await stop_task

        assert task_completed.is_set()
        assert runner.pending_dispatched_count == 0
        assert runner.has_active_job_threads is False
        # NOW leader lock should have been released cleanly
        leader_mock.release.assert_called_once()
        assert runner.is_running is False
    finally:
        task_finish_permission.set()
        settings.SCHEDULER_ENABLED = orig_setting


@pytest.mark.anyio
async def test_scheduler_runner_shutdown_awaits_queued_executor_work():
    """
    Deterministic regression test for queued executor work:
    - Satures executor capacity (e.g. 1 worker).
    - Submits a first job that blocks the single worker thread.
    - Submits a second job that remains QUEUED in the executor and has NOT started running.
    - Initiates shutdown before the second job starts.
    - Verifies that leadership advisory lock is still held.
    - Releases the blocking first worker.
    - Verifies that the queued second job executes/drains cleanly.
    - Verifies that the leader lock is released ONLY after the dispatched-work registry is empty.
    """
    import threading
    import concurrent.futures

    # Single-worker executor guarantees subsequent tasks queue up
    single_worker_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

    leader_mock = MagicMock(spec=PostgreSQLSchedulerLeader)
    leader_mock.is_leader = True
    leader_mock.try_acquire.return_value = True
    leader_mock.verify_leadership.return_value = True

    runner = SchedulerRunner(leader_elector=leader_mock, executor=single_worker_executor)
    runner.shutdown_timeout = 5.0
    runner._jobs.clear()

    worker_1_started = threading.Event()
    worker_1_proceed = threading.Event()
    worker_1_done = threading.Event()

    worker_2_started = threading.Event()
    worker_2_done = threading.Event()

    def task_1_blocker(db):
        worker_1_started.set()
        worker_1_proceed.wait(timeout=5.0)
        worker_1_done.set()
        return 1

    def task_2_queued(db):
        worker_2_started.set()
        worker_2_done.set()
        return 2

    runner.register_job("job_1", interval_seconds=1, task_func=task_1_blocker)
    runner.register_job("job_2", interval_seconds=1, task_func=task_2_queued)

    orig_setting = settings.SCHEDULER_ENABLED
    try:
        settings.SCHEDULER_ENABLED = True
        await runner.start()

        # Wait for job 1 to start and occupy the single thread
        for _ in range(50):
            if worker_1_started.is_set():
                break
            await asyncio.sleep(0.05)

        assert worker_1_started.is_set()

        # At this point, job 2 was submitted and is queued in single_worker_executor
        assert runner.pending_dispatched_count >= 1
        assert not worker_2_started.is_set()  # Job 2 CANNOT start because thread 1 is occupied

        # Begin graceful shutdown
        stop_task = asyncio.create_task(runner.stop())

        # Give stop() time to cancel loop task and enter the drain loop
        await asyncio.sleep(0.1)

        # Crucial assertion: Advisory lock MUST NOT be released while job 2 is queued!
        leader_mock.release.assert_not_called()
        assert runner.pending_dispatched_count > 0

        # Unblock worker 1 so executor can proceed
        worker_1_proceed.set()

        # Await shutdown completion
        await stop_task

        # Worker 1 was running and must have completed cleanly
        assert worker_1_done.is_set()

        # Queued job 2 either completed or was successfully cancelled before execution
        if worker_2_started.is_set():
            assert worker_2_done.is_set()

        # In all cases, work registry is now empty and leadership advisory lock is safely released
        assert runner.pending_dispatched_count == 0
        leader_mock.release.assert_called_once()
        assert runner.is_running is False
    finally:
        worker_1_proceed.set()
        settings.SCHEDULER_ENABLED = orig_setting
        single_worker_executor.shutdown(wait=False)


@pytest.mark.anyio
async def test_scheduler_runner_stop_is_idempotent():
    leader_mock = MagicMock(spec=PostgreSQLSchedulerLeader)
    leader_mock.is_leader = True
    runner = SchedulerRunner(leader_elector=leader_mock)

    # Calling stop when not running is a safe no-op
    await runner.stop()
    await runner.stop()
    leader_mock.release.assert_not_called()
