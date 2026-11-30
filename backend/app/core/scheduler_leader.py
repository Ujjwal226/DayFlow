import logging
from typing import Optional
from sqlalchemy import text
from sqlalchemy.engine import Engine, Connection

logger = logging.getLogger("dayflow.scheduler.leader")


class PostgreSQLSchedulerLeader:
    """
    Manages scheduler leadership election via PostgreSQL session-level advisory locks.

    Guarantees:
    - Uses `pg_try_advisory_lock(key)` on a dedicated, persistent database connection.
    - Session-level locks survive transaction boundaries and stay held as long as the connection remains open.
    - If the connection drops or database restarts, PostgreSQL automatically releases the advisory lock.
    - If leadership is lost or fails verification, the runner relinquishes leader status immediately.
    - Releasing leadership executes `pg_advisory_unlock(key)` and closes the dedicated connection cleanly.
    - Gracefully rejects non-PostgreSQL engines (e.g. SQLite) with clear documentation.
    """

    def __init__(self, engine: Engine, lock_id: int):
        self.engine = engine
        self.lock_id = lock_id
        self._connection: Optional[Connection] = None
        self._is_leader: bool = False

    @property
    def is_leader(self) -> bool:
        return self._is_leader

    def is_postgresql(self) -> bool:
        return self.engine.dialect.name == "postgresql"

    def try_acquire(self) -> bool:
        """
        Attempts non-blocking acquisition of the session-level advisory lock.
        Returns True if leadership acquired, False otherwise.
        """
        if not self.is_postgresql():
            logger.warning(
                "PostgreSQL advisory locks are not supported on dialect '%s'. Scheduler leadership disabled.",
                self.engine.dialect.name,
            )
            self._is_leader = False
            return False

        if self._is_leader and self._connection is not None:
            # Already holding leadership; verify connection health
            if self.verify_leadership():
                return True
            else:
                self.release()

        try:
            # Obtain a dedicated connection from the engine
            conn = self.engine.connect()
            # Non-blocking lock attempt: returns true (1) if acquired, false (0) if another session holds it
            result = conn.execute(
                text("SELECT pg_try_advisory_lock(:lock_id)"),
                {"lock_id": self.lock_id},
            ).scalar()

            if bool(result):
                self._connection = conn
                self._is_leader = True
                logger.info(
                    "Acquired PostgreSQL scheduler leadership advisory lock (id=%d)",
                    self.lock_id,
                )
                return True
            else:
                # Could not acquire lock; another worker is currently leader
                conn.close()
                self._connection = None
                self._is_leader = False
                return False
        except Exception as e:
            logger.warning(
                "Failed to attempt scheduler leadership acquisition: %s",
                str(e),
            )
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
            self._connection = None
            self._is_leader = False
            return False

    def verify_leadership(self) -> bool:
        """
        Verifies that the dedicated connection is alive and still holds the session advisory lock.
        """
        if not self._is_leader or self._connection is None:
            return False

        try:
            # Execute quick probe to verify connection health and lock status
            # pg_locks query confirms this specific session still holds the lock
            res = self._connection.execute(
                text(
                    "SELECT 1 FROM pg_locks "
                    "WHERE locktype = 'advisory' "
                    "AND objid = :lock_id "
                    "AND pid = pg_backend_pid()"
                ),
                {"lock_id": self.lock_id},
            ).scalar()

            if res == 1:
                return True
            else:
                logger.warning(
                    "Scheduler advisory lock %d no longer held by current connection backend pid.",
                    self.lock_id,
                )
                self._is_leader = False
                return False
        except Exception as e:
            logger.warning("Connection error verifying scheduler leadership: %s", str(e))
            self._is_leader = False
            return False

    def release(self) -> None:
        """
        Releases the advisory lock and closes the dedicated connection.
        """
        if self._connection is not None:
            try:
                if not self._connection.closed:
                    self._connection.execute(
                        text("SELECT pg_advisory_unlock(:lock_id)"),
                        {"lock_id": self.lock_id},
                    )
                    logger.info(
                        "Released PostgreSQL scheduler leadership advisory lock (id=%d)",
                        self.lock_id,
                    )
            except Exception as e:
                logger.warning("Error releasing advisory unlock: %s", str(e))
            finally:
                try:
                    self._connection.close()
                except Exception:
                    pass
                self._connection = None

        self._is_leader = False
