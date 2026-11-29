import uuid
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class GoogleCalendarConnection(Base):
    """Stores a user's Google Calendar OAuth 2.0 integration and encrypted tokens."""

    __tablename__ = "google_calendar_connections"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    google_email: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Selected Google Calendar ID to sync with (e.g. 'primary' or specific calendar id)
    selected_calendar_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    selected_calendar_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    sync_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sync_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[str] = mapped_column(String(32), default="IDLE", nullable=False)  # IDLE, SUCCESS, FAILED, SYNCING
    last_sync_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", backref="google_calendar_connection")
    event_mappings = relationship("GoogleCalendarEventMapping", back_populates="connection", cascade="all, delete-orphan")


class GoogleCalendarEventMapping(Base):
    """Maps DayFlow internal CalendarEvent to Google Calendar external event ID."""

    __tablename__ = "google_calendar_event_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_calendar_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calendar_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    google_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    google_calendar_id: Mapped[str] = mapped_column(String(255), nullable=False)
    etag: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_synced_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    connection = relationship("GoogleCalendarConnection", back_populates="event_mappings")
    event = relationship("CalendarEvent", backref="google_mapping")

    __table_args__ = (
        Index("ix_gcal_mappings_conn_google_event", "connection_id", "google_event_id", unique=True),
        Index("ix_gcal_mappings_user_event", "user_id", "event_id", unique=True),
    )


class GoogleCalendarConflict(Base):
    """Stores detected conflicts between DayFlow local event and Google Calendar remote event."""

    __tablename__ = "google_calendar_conflicts"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_calendar_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    local_event_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calendar_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    google_event_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    google_calendar_id: Mapped[str] = mapped_column(String(255), nullable=False)

    conflict_type: Mapped[str] = mapped_column(String(64), nullable=False)  # MODIFIED_BOTH, DELETED_LOCAL_MODIFIED_REMOTE, MODIFIED_LOCAL_DELETED_REMOTE
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False, index=True)  # PENDING, RESOLVED, IGNORED
    resolution_choice: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # KEEP_LOCAL, KEEP_GOOGLE, MERGE

    local_snapshot: Mapped[str] = mapped_column(Text, nullable=False)  # JSON string snapshot of local event
    remote_snapshot: Mapped[str] = mapped_column(Text, nullable=False)  # JSON string snapshot of remote event
    remote_etag: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    remote_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User")
    connection = relationship("GoogleCalendarConnection")
    local_event = relationship("CalendarEvent")

    __table_args__ = (
        Index("ix_gcal_conflicts_user_status", "user_id", "status"),
        Index("ix_gcal_conflicts_conn_google_event", "connection_id", "google_event_id"),
    )


class AutomationRule(Base):
    """User-configured automation rule with structured triggers, conditions, and actions."""

    __tablename__ = "automation_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Trigger specification, e.g.
    # trigger_type: "TASK_COMPLETED", "TASK_OVERDUE", "TASK_CREATED", "BUDGET_THRESHOLD", "FOCUS_SESSION_COMPLETED", "SCHEDULED"
    trigger_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    trigger_config: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON string

    # Conditions specification (JSON array of condition objects)
    conditions: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON string

    # Actions specification (JSON array of action objects)
    actions: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON string

    # Execution stats & rate control
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    execution_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", backref="automation_rules")
    executions = relationship("AutomationExecution", back_populates="rule", cascade="all, delete-orphan")


class AutomationExecution(Base):
    """Log of an individual execution run for an automation rule."""

    __tablename__ = "automation_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    rule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    trigger_event: Mapped[str] = mapped_column(String(64), nullable=False)
    # Deduplication key for idempotency: e.g. "task:<task_id>:TASK_COMPLETED:<date>"
    dedup_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="SUCCESS", nullable=False, index=True)  # SUCCESS, FAILED, SKIPPED
    action_results: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON array
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    rule = relationship("AutomationRule", back_populates="executions")
    user = relationship("User")

    __table_args__ = (
        Index(
            "ix_auto_exec_rule_dedup",
            "rule_id",
            "dedup_key",
            unique=True,
            postgresql_where=text("dedup_key IS NOT NULL"),
            sqlite_where=text("dedup_key IS NOT NULL"),
        ),
    )


class ProductivityRecommendation(Base):
    """Explainable, actionable productivity or financial recommendation for a user."""

    __tablename__ = "productivity_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # PRODUCTIVITY, FOCUS, GOAL, FINANCE
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(String(255), nullable=False)
    suggested_action: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="MEDIUM", nullable=False)  # HIGH, MEDIUM, LOW
    dedup_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    
    is_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    dismissed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    user = relationship("User", backref="productivity_recommendations")

    __table_args__ = (
        Index("ix_prod_rec_user_dedup", "user_id", "dedup_key", unique=True),
        Index("ix_prod_rec_user_dismissed", "user_id", "is_dismissed"),
    )

