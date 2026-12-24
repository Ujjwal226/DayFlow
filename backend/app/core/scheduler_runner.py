import asyncio
import concurrent.futures
import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional, Set
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.scheduler_leader import PostgreSQLSchedulerLeader
from app.db.session import SessionLocal, engine
from app.services.scheduler_service import ReminderSchedulerService
from app.services.recurring_task_service import RecurringTaskService

logger = logging.getLogger("dayflow.scheduler.runner")


@dataclass
class JobExecutionStats:
    name: str
    interval_seconds: int
    last_run_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_failure_at: Optional[datetime] = None
    last_duration_ms: int = 0
    consecutive_failures: int = 0
    last_error: Optional[str] = None
    is_running: bool = False


class ScheduledJob:
    """Represents a discrete scheduled task managed by the scheduler runner."""

    def __init__(
        self,
        name: str,
        interval_seconds: int,
        task_func: Callable[[Session], int],
        description: str = "",
    ):
        self.name = name
        self.interval_seconds = interval_seconds
        self.task_func = task_func
        self.description = description
        self.stats = JobExecutionStats(name=name, interval_seconds=interval_seconds)
        self._lock = asyncio.Lock()

    def execute(self, runner: Optional["SchedulerRunner"] = None) -> asyncio.Task:
        """
        Launches job execution in an asyncio.Task so execute() itself does not block
        job dispatching or get cancelled prematurely.
        """
        active_runner = runner or scheduler_runner
        return asyncio.create_task(self._execute_internal(active_runner))

    async def _execute_internal(self, runner: "SchedulerRunner") -> None:
        if self._lock.locked():
            logger.warning("Job '%s' is already running; skipping overlapping execution.", self.name)
            return

        async with self._lock:
            self.stats.is_running = True
            now = datetime.now(timezone.utc)
            self.stats.last_run_at = now
            start_perf = time.perf_counter()

            logger.info("Executing scheduled job '%s'...", self.name)
            try:
                # Submit work to runner's tracked executor, bridging concurrent.futures.Future
                processed = await runner.submit_job_work(self._run_with_db)
                duration_ms = int((time.perf_counter() - start_perf) * 1000)
                self.stats.last_duration_ms = duration_ms
                self.stats.last_success_at = datetime.now(timezone.utc)
                self.stats.consecutive_failures = 0
                self.stats.last_error = None
                logger.info(
                    "Completed scheduled job '%s' in %d ms (processed=%d).",
                    self.name,
                    duration_ms,
                    processed,
                )
            except asyncio.CancelledError:
                # Cancelled by runner during shutdown; re-raise after recording execution timing
                duration_ms = int((time.perf_counter() - start_perf) * 1000)
                self.stats.last_duration_ms = duration_ms
                raise
            except Exception as e:
                duration_ms = int((time.perf_counter() - start_perf) * 1000)
                self.stats.last_duration_ms = duration_ms
                self.stats.last_failure_at = datetime.now(timezone.utc)
                self.stats.consecutive_failures += 1
                self.stats.last_error = str(e)
                logger.error(
                    "Error executing scheduled job '%s' after %d ms: %s",
                    self.name,
                    duration_ms,
                    str(e),
                    exc_info=True,
                )
            finally:
                self.stats.is_running = False

    def _run_with_db(self) -> int:
        db: Session = SessionLocal()
        try:
            return self.task_func(db)
        finally:
            db.close()


class SchedulerRunner:
    """
    Background scheduler runner integrated with FastAPI application lifecycle.

    Guarantees:
    - Only runs when settings.SCHEDULER_ENABLED is True.
    - PostgreSQL session advisory lock ensures exactly one leader node executes scheduled jobs across cluster.
    - Non-leaders continuously retry leadership at configured poll interval without executing jobs.
    - Job overlap prevention: individual job runs cannot overlap with themselves.
    - Graceful shutdown: tracks every dispatched executor future from queue to finish, awaits completion,
      and only releases PostgreSQL advisory lock after all dispatched work is confirmed complete.
    - Provides observability statistics on registered jobs and leadership status without leaking exceptions.
    """

    def __init__(
        self,
        leader_elector: Optional[PostgreSQLSchedulerLeader] = None,
        executor: Optional[concurrent.futures.ThreadPoolExecutor] = None,
    ):
        self.leader = leader_elector or PostgreSQLSchedulerLeader(
            engine=engine,
            lock_id=settings.SCHEDULER_LOCK_ID,
        )
        self.poll_interval = settings.SCHEDULER_POLL_INTERVAL_SECONDS
        self.shutdown_timeout = settings.SCHEDULER_SHUTDOWN_TIMEOUT_SECONDS
        self._running = False
        self._loop_task: Optional[asyncio.Task] = None
        self._jobs: Dict[str, ScheduledJob] = {}
        self._executor = executor or concurrent.futures.ThreadPoolExecutor(
            max_workers=min(16, (concurrent.futures.thread._worker_threads or 1) + 4)
            if hasattr(concurrent.futures.thread, "_worker_threads") else 8,
            thread_name_prefix="DayFlowSchedulerWorker",
        )
        self._owns_executor = executor is None
        self._pending_futures: Set[concurrent.futures.Future] = set()
        self._futures_lock = threading.Lock()
        self._stop_lock = asyncio.Lock()
        self._register_default_jobs()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_leader(self) -> bool:
        return self.leader.is_leader

    @property
    def pending_dispatched_count(self) -> int:
        """Returns the number of dispatched executor operations currently queued or executing."""
        with self._futures_lock:
            return len(self._pending_futures)

    async def submit_job_work(self, func: Callable[[], int]) -> int:
        """
        Submits job work to the underlying ThreadPoolExecutor while reliably registering
        its concurrent.futures.Future in the tracked pending registry *before* submission.
        """
        loop = asyncio.get_running_loop()

        if not self._running:
            raise RuntimeError("Scheduler is stopped; new job work cannot be submitted.")

        # Submit to executor and register in pending registry under thread lock
        with self._futures_lock:
            cf_future = self._executor.submit(func)
            self._pending_futures.add(cf_future)

        # Thread-safe callback when concurrent.futures.Future finishes (whether done, cancelled, or failed)
        def _on_future_done(f: concurrent.futures.Future) -> None:
            with self._futures_lock:
                self._pending_futures.discard(f)

        cf_future.add_done_callback(_on_future_done)

        # Wrap concurrent.futures.Future into asyncio.Future
        async_fut = asyncio.wrap_future(cf_future, loop=loop)
        try:
            return await async_fut
        except asyncio.CancelledError:
            # If asyncio wrapper is cancelled during shutdown, do NOT discard cf_future here;
            # the _on_future_done callback will remove it only when the underlying thread actually exits.
            raise

    def _register_default_jobs(self) -> None:
        """Registers all 9 existing DayFlow background operations."""

        # 1. Due reminders (every 30s)
        self.register_job(
            "due_reminders",
            interval_seconds=30,
            task_func=lambda db: ReminderSchedulerService(db).process_due_reminders(),
            description="Processes pending and snoozed due reminders",
        )

        # 2. Email outbox dispatch (every 30s)
        self.register_job(
            "email_dispatch",
            interval_seconds=30,
            task_func=lambda db: ReminderSchedulerService(db).process_pending_emails(),
            description="Dispatches pending outbox emails with retry backoff",
        )

        # 3. Abandoned email delivery recovery (every 120s)
        self.register_job(
            "email_recovery",
            interval_seconds=120,
            task_func=lambda db: ReminderSchedulerService(db).notification_repo.recover_abandoned_email_deliveries(
                datetime.now(timezone.utc) - timedelta(minutes=5)
            ),
            description="Recovers email deliveries stuck in PROCESSING from crashed workers",
        )

        # 4. Goal overdue and deadline notifications (every 300s)
        self.register_job(
            "goal_notifications",
            interval_seconds=300,
            task_func=lambda db: ReminderSchedulerService(db).process_goal_notifications(),
            description="Generates notifications for approaching or overdue goals and milestones",
        )

        # 5. Recurring financial transactions generation (every 300s)
        self.register_job(
            "recurring_finance",
            interval_seconds=300,
            task_func=lambda db: ReminderSchedulerService(db).process_recurring_financial_transactions(),
            description="Generates due recurring financial transactions with concurrency locking",
        )

        # 6. Budget alert monitoring (every 300s)
        self.register_job(
            "budget_alerts",
            interval_seconds=300,
            task_func=lambda db: ReminderSchedulerService(db).process_budget_notifications(),
            description="Monitors budgets and emits threshold warnings (75%, 90%, 100%)",
        )

        # 7. Scheduled workflow automations (every 60s)
        self.register_job(
            "scheduled_automations",
            interval_seconds=60,
            task_func=lambda db: ReminderSchedulerService(db).process_scheduled_automations(),
            description="Evaluates time-based automations, overdue task alerts, and calendar event approaches",
        )

        # 8. Google Calendar synchronization (every 300s)
        self.register_job(
            "google_calendar_sync",
            interval_seconds=300,
            task_func=lambda db: ReminderSchedulerService(db).sync_all_google_calendars(),
            description="Synchronizes active Google Calendar connections with conditional locking",
        )

        # 9. Recurring task occurrences generation (every 300s)
        self.register_job(
            "recurring_tasks",
            interval_seconds=300,
            task_func=lambda db: RecurringTaskService(db).generate_due_occurrences(),
            description="Generates due task instances from active recurring task templates",
        )

    def register_job(
        self,
        name: str,
        interval_seconds: int,
        task_func: Callable[[Session], int],
        description: str = "",
    ) -> None:
        self._jobs[name] = ScheduledJob(
            name=name,
            interval_seconds=interval_seconds,
            task_func=task_func,
            description=description,
        )

    def run_due_jobs_once(self) -> Optional[Dict[str, int]]:
        """
        Execute all registered due-job processors once using isolated DB sessions.
        Used by the protected external trigger endpoint (e.g., GitHub Actions cron)
        when SCHEDULER_ENABLED=false on serverless/free-tier hosting.

        On PostgreSQL, acquires the session-level advisory lock via
        PostgreSQLSchedulerLeader so multiple Render instances or concurrent
        triggers cannot execute jobs simultaneously. Returns None if the lock
        is already held.
        """
        use_pg_lock = self.leader.is_postgresql()
        if use_pg_lock and not self.leader.try_acquire():
            logger.warning("Could not acquire PostgreSQL advisory lock; another instance is running.")
            return None

        results: Dict[str, int] = {}
        try:
            for name, job in self._jobs.items():
                db: Session = SessionLocal()
                try:
                    results[name] = job.task_func(db)
                except Exception:
                    logger.exception("Error executing triggered job '%s'", name)
                    results[name] = -1
                finally:
                    db.close()
            return results
        finally:
            if use_pg_lock:
                self.leader.release()

    def get_job_stats(self) -> Dict[str, Dict]:
        res = {}
        for name, job in self._jobs.items():
            res[name] = {
                "name": job.name,
                "description": job.description,
                "interval_seconds": job.interval_seconds,
                "last_run_at": job.stats.last_run_at.isoformat() if job.stats.last_run_at else None,
                "last_success_at": job.stats.last_success_at.isoformat() if job.stats.last_success_at else None,
                "last_failure_at": job.stats.last_failure_at.isoformat() if job.stats.last_failure_at else None,
                "last_duration_ms": job.stats.last_duration_ms,
                "consecutive_failures": job.stats.consecutive_failures,
                "has_error": job.stats.last_error is not None,
                "is_running": job.stats.is_running,
            }
        return res

    def get_health_status(self) -> Dict:
        return {
            "enabled": settings.SCHEDULER_ENABLED,
            "running": self._running,
            "is_leader": self.is_leader,
            "lock_id": settings.SCHEDULER_LOCK_ID,
            "poll_interval_seconds": self.poll_interval,
            "jobs_count": len(self._jobs),
            "jobs": self.get_job_stats(),
        }

    @property
    def has_active_job_threads(self) -> bool:
        """Returns True if any dispatched job operation is pending (queued or executing)."""
        return self.pending_dispatched_count > 0

    async def start(self) -> None:
        """Starts the scheduler lifecycle background task."""
        if not settings.SCHEDULER_ENABLED:
            logger.info("DayFlow scheduler is disabled (SCHEDULER_ENABLED=False).")
            return

        if self._running:
            logger.warning("Scheduler runner is already running.")
            return

        self._running = True
        logger.info("Starting DayFlow background scheduler runner...")
        self._loop_task = asyncio.create_task(self._main_loop())

    async def stop(self) -> None:
        """
        Gracefully stops the scheduler runner and releases the advisory lock.

        Shutdown Lifecycle Guarantees:
        1. Immediately sets _running = False so no new jobs or ticks can be dispatched.
        2. Cancels and awaits the scheduler loop task.
        3. Waits for all dispatched executor futures (both queued and running) to complete or cancel.
           The PostgreSQL advisory lock is NEVER released while any dispatched executor operation is pending.
        4. Releases the leader lock only after the dispatched work registry is empty (pending_dispatched_count == 0).
        5. Closes the dedicated PostgreSQL connection after unlocking.
        6. Idempotent: safe to invoke repeatedly or when already stopped.
        """
        async with self._stop_lock:
            if not self._running:
                return

            logger.info("Stopping DayFlow scheduler runner...")
            self._running = False

            if self._loop_task and not self._loop_task.done():
                self._loop_task.cancel()
                try:
                    await asyncio.wait_for(self._loop_task, timeout=self.shutdown_timeout)
                except (asyncio.CancelledError, asyncio.TimeoutError):
                    pass

            # Wait for all dispatched executor operations (queued and actively running) to finish.
            # Advisory lock release MUST NOT occur while any dispatched future is pending.
            start_wait = time.perf_counter()
            while self.pending_dispatched_count > 0:
                elapsed = time.perf_counter() - start_wait
                if elapsed >= self.shutdown_timeout:
                    logger.warning(
                        "Scheduler shutdown timeout of %d s reached while %d dispatched operations remain. "
                        "Waiting for in-flight operations to complete before releasing leadership lock...",
                        self.shutdown_timeout,
                        self.pending_dispatched_count,
                    )
                await asyncio.sleep(0.05)

            # Shut down executor if owned
            if self._owns_executor:
                self._executor.shutdown(wait=False, cancel_futures=False)

            # Release leadership lock cleanly only after all dispatched work is finished
            self.leader.release()
            logger.info("DayFlow scheduler runner stopped cleanly.")

    async def _main_loop(self) -> None:
        """Main coordinator loop for leadership acquisition and job scheduling."""

        # Track when each job is next due
        next_run_times: Dict[str, datetime] = {
            name: datetime.now(timezone.utc) for name in self._jobs
        }

        while self._running:
            try:
                # 1. Attempt or verify leadership
                if not self.is_leader:
                    acquired = await asyncio.to_thread(self.leader.try_acquire)
                    if not acquired:
                        # Another instance is leader; sleep and re-check
                        await asyncio.sleep(self.poll_interval)
                        continue

                # 2. Verify connection & lock integrity
                is_valid = await asyncio.to_thread(self.leader.verify_leadership)
                if not is_valid:
                    logger.warning("Lost scheduler leadership advisory lock. Relinquishing leader state.")
                    self.leader.release()
                    await asyncio.sleep(self.poll_interval)
                    continue

                # 3. We are verified leader: run any due jobs
                now = datetime.now(timezone.utc)
                due_jobs: List[ScheduledJob] = []

                for name, job in self._jobs.items():
                    if now >= next_run_times.get(name, now):
                        due_jobs.append(job)
                        next_run_times[name] = now + timedelta(seconds=job.interval_seconds)

                # Dispatch due jobs concurrently (each job isolates its execution and error)
                if due_jobs:
                    await asyncio.gather(
                        *(job.execute(self) for job in due_jobs),
                        return_exceptions=True,
                    )

                # Short sleep between schedule ticks
                await asyncio.sleep(1)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Unexpected error in scheduler main loop: %s", str(e), exc_info=True)
                await asyncio.sleep(self.poll_interval)


# Global singleton instance for application lifespan
scheduler_runner = SchedulerRunner()
