import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import select, and_, desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.integration import (
    GoogleCalendarConnection,
    GoogleCalendarEventMapping,
    GoogleCalendarConflict,
    AutomationRule,
    AutomationExecution,
    ProductivityRecommendation,
)


class IntegrationRepository:
    def __init__(self, db: Session):
        self.db = db

    # ---------------- Google Calendar Connection ----------------

    def get_google_connection(self, user_id: uuid.UUID) -> Optional[GoogleCalendarConnection]:
        stmt = select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_all_active_google_connections(self) -> List[GoogleCalendarConnection]:
        stmt = select(GoogleCalendarConnection).where(
            and_(
                GoogleCalendarConnection.sync_enabled == True,
                GoogleCalendarConnection.selected_calendar_id.isnot(None),
            )
        )
        return list(self.db.execute(stmt).scalars().all())

    def create_or_update_google_connection(
        self,
        user_id: uuid.UUID,
        google_email: str,
        encrypted_access_token: str,
        encrypted_refresh_token: Optional[str] = None,
        token_expires_at: Optional[datetime] = None,
    ) -> GoogleCalendarConnection:
        conn = self.get_google_connection(user_id)
        if conn:
            conn.google_email = google_email
            conn.encrypted_access_token = encrypted_access_token
            if encrypted_refresh_token:
                conn.encrypted_refresh_token = encrypted_refresh_token
            conn.token_expires_at = token_expires_at
            conn.last_sync_status = "IDLE"
            conn.last_sync_error = None
        else:
            conn = GoogleCalendarConnection(
                user_id=user_id,
                google_email=google_email,
                encrypted_access_token=encrypted_access_token,
                encrypted_refresh_token=encrypted_refresh_token,
                token_expires_at=token_expires_at,
                sync_enabled=True,
                last_sync_status="IDLE",
            )
            self.db.add(conn)
        self.db.commit()
        self.db.refresh(conn)
        return conn

    def delete_google_connection(self, conn: GoogleCalendarConnection) -> None:
        self.db.delete(conn)
        self.db.commit()

    # ---------------- Event Mappings ----------------

    def get_mapping_by_event(self, user_id: uuid.UUID, event_id: uuid.UUID) -> Optional[GoogleCalendarEventMapping]:
        stmt = select(GoogleCalendarEventMapping).where(
            and_(
                GoogleCalendarEventMapping.user_id == user_id,
                GoogleCalendarEventMapping.event_id == event_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_mapping_by_google_id(self, connection_id: uuid.UUID, google_event_id: str) -> Optional[GoogleCalendarEventMapping]:
        stmt = select(GoogleCalendarEventMapping).where(
            and_(
                GoogleCalendarEventMapping.connection_id == connection_id,
                GoogleCalendarEventMapping.google_event_id == google_event_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_event_mapping(
        self,
        connection_id: uuid.UUID,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        google_event_id: str,
        google_calendar_id: str,
        etag: Optional[str] = None,
        last_synced_hash: Optional[str] = None,
    ) -> GoogleCalendarEventMapping:
        mapping = GoogleCalendarEventMapping(
            connection_id=connection_id,
            user_id=user_id,
            event_id=event_id,
            google_event_id=google_event_id,
            google_calendar_id=google_calendar_id,
            etag=etag,
            last_synced_hash=last_synced_hash,
        )
        self.db.add(mapping)
        self.db.commit()
        self.db.refresh(mapping)
        return mapping

    def delete_event_mapping(self, mapping: GoogleCalendarEventMapping) -> None:
        self.db.delete(mapping)
        self.db.commit()

    # ---------------- Automation Rules ----------------

    def get_automation_rules_by_user(self, user_id: uuid.UUID) -> List[AutomationRule]:
        stmt = select(AutomationRule).where(AutomationRule.user_id == user_id).order_by(desc(AutomationRule.created_at))
        return list(self.db.execute(stmt).scalars().all())

    def get_active_automation_rules_by_trigger(self, trigger_type: str) -> List[AutomationRule]:
        stmt = select(AutomationRule).where(
            and_(
                AutomationRule.is_active == True,
                AutomationRule.trigger_type == trigger_type,
            )
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_automation_rule_by_id(self, rule_id: uuid.UUID, user_id: uuid.UUID) -> Optional[AutomationRule]:
        stmt = select(AutomationRule).where(
            and_(
                AutomationRule.id == rule_id,
                AutomationRule.user_id == user_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_automation_rule(
        self,
        user_id: uuid.UUID,
        name: str,
        trigger_type: str,
        trigger_config: dict,
        conditions: list,
        actions: list,
        description: Optional[str] = None,
        is_active: bool = True,
    ) -> AutomationRule:
        rule = AutomationRule(
            user_id=user_id,
            name=name,
            description=description,
            is_active=is_active,
            trigger_type=trigger_type,
            trigger_config=json.dumps(trigger_config),
            conditions=json.dumps(conditions),
            actions=json.dumps(actions),
        )
        self.db.add(rule)
        self.db.commit()
        self.db.refresh(rule)
        return rule

    def update_automation_rule(self, rule: AutomationRule, **kwargs) -> AutomationRule:
        for k, v in kwargs.items():
            if v is not None:
                if k in ("trigger_config", "conditions", "actions") and isinstance(v, (dict, list)):
                    setattr(rule, k, json.dumps(v))
                else:
                    setattr(rule, k, v)
        self.db.commit()
        self.db.refresh(rule)
        return rule

    def delete_automation_rule(self, rule: AutomationRule) -> None:
        self.db.delete(rule)
        self.db.commit()

    # ---------------- Automation Executions ----------------

    def create_automation_execution(
        self,
        rule_id: uuid.UUID,
        user_id: uuid.UUID,
        trigger_event: str,
        status: str,
        action_results: list,
        dedup_key: Optional[str] = None,
        error_message: Optional[str] = None,
        execution_time_ms: int = 0,
        commit: bool = True,
    ) -> AutomationExecution:
        execution = AutomationExecution(
            rule_id=rule_id,
            user_id=user_id,
            trigger_event=trigger_event,
            dedup_key=dedup_key,
            status=status,
            action_results=json.dumps(action_results),
            error_message=error_message,
            execution_time_ms=execution_time_ms,
        )
        self.db.add(execution)
        if commit:
            self.db.commit()
            self.db.refresh(execution)
        else:
            self.db.flush()
        return execution

    def claim_automation_execution(
        self,
        rule_id: uuid.UUID,
        user_id: uuid.UUID,
        trigger_event: str,
        dedup_key: Optional[str],
    ) -> Optional[AutomationExecution]:
        """
        Atomically claims execution for a given (rule_id, dedup_key).
        Returns the new AutomationExecution with status='RUNNING' if claimed,
        or None if an execution with the same dedup_key was already claimed or completed.
        If dedup_key is None, a new execution is always created.
        """
        if dedup_key is not None and self.has_execution_record(rule_id, dedup_key):
            return None

        execution = AutomationExecution(
            rule_id=rule_id,
            user_id=user_id,
            trigger_event=trigger_event,
            dedup_key=dedup_key,
            status="RUNNING",
            action_results="[]",
            execution_time_ms=0,
        )
        try:
            # Use a savepoint to catch unique constraint conflicts without rolling back the outer transaction
            with self.db.begin_nested():
                self.db.add(execution)
                self.db.flush()
            return execution
        except IntegrityError:
            # Another worker already claimed this (rule_id, dedup_key)
            return None

    def has_execution_record(self, rule_id: uuid.UUID, dedup_key: str) -> bool:
        stmt = select(AutomationExecution.id).where(
            and_(
                AutomationExecution.rule_id == rule_id,
                AutomationExecution.dedup_key == dedup_key,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none() is not None

    def get_executions_by_rule(self, rule_id: uuid.UUID, user_id: uuid.UUID, limit: int = 50) -> List[AutomationExecution]:
        stmt = select(AutomationExecution).where(
            and_(
                AutomationExecution.rule_id == rule_id,
                AutomationExecution.user_id == user_id,
            )
        ).order_by(desc(AutomationExecution.created_at)).limit(limit)
        return list(self.db.execute(stmt).scalars().all())

    def get_executions_by_user(self, user_id: uuid.UUID, limit: int = 50) -> List[AutomationExecution]:
        stmt = select(AutomationExecution).where(
            AutomationExecution.user_id == user_id
        ).order_by(desc(AutomationExecution.created_at)).limit(limit)
        return list(self.db.execute(stmt).scalars().all())

    # ---------------- Recommendations ----------------

    def get_recommendations_by_user(self, user_id: uuid.UUID, include_dismissed: bool = False) -> List[ProductivityRecommendation]:
        conditions = [ProductivityRecommendation.user_id == user_id]
        if not include_dismissed:
            conditions.append(ProductivityRecommendation.is_dismissed == False)
        stmt = select(ProductivityRecommendation).where(and_(*conditions)).order_by(desc(ProductivityRecommendation.created_at))
        return list(self.db.execute(stmt).scalars().all())

    def get_recommendation_by_id(self, rec_id: uuid.UUID, user_id: uuid.UUID) -> Optional[ProductivityRecommendation]:
        stmt = select(ProductivityRecommendation).where(
            and_(
                ProductivityRecommendation.id == rec_id,
                ProductivityRecommendation.user_id == user_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def upsert_recommendation(
        self,
        user_id: uuid.UUID,
        category: str,
        title: str,
        explanation: str,
        evidence: str,
        suggested_action: str,
        priority: str,
        dedup_key: str,
    ) -> ProductivityRecommendation:
        stmt = select(ProductivityRecommendation).where(
            and_(
                ProductivityRecommendation.user_id == user_id,
                ProductivityRecommendation.dedup_key == dedup_key,
            )
        )
        existing = self.db.execute(stmt).scalar_one_or_none()
        if existing:
            existing.title = title
            existing.explanation = explanation
            existing.evidence = evidence
            existing.suggested_action = suggested_action
            existing.priority = priority
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            rec = ProductivityRecommendation(
                user_id=user_id,
                category=category,
                title=title,
                explanation=explanation,
                evidence=evidence,
                suggested_action=suggested_action,
                priority=priority,
                dedup_key=dedup_key,
            )
            self.db.add(rec)
            self.db.commit()
            self.db.refresh(rec)
            return rec

    # ---------------- Google Calendar Conflicts ----------------

    def create_conflict(
        self,
        user_id: uuid.UUID,
        connection_id: uuid.UUID,
        local_event_id: Optional[uuid.UUID],
        google_event_id: str,
        google_calendar_id: str,
        conflict_type: str,
        local_snapshot: str,
        remote_snapshot: str,
        remote_etag: Optional[str] = None,
        remote_updated_at: Optional[datetime] = None,
    ) -> GoogleCalendarConflict:
        # Check if an unresolved conflict for this connection and google_event_id already exists
        stmt = select(GoogleCalendarConflict).where(
            and_(
                GoogleCalendarConflict.connection_id == connection_id,
                GoogleCalendarConflict.google_event_id == google_event_id,
                GoogleCalendarConflict.status == "PENDING",
            )
        )
        existing = self.db.execute(stmt).scalar_one_or_none()
        if existing:
            existing.conflict_type = conflict_type
            existing.local_snapshot = local_snapshot
            existing.remote_snapshot = remote_snapshot
            existing.remote_etag = remote_etag
            existing.remote_updated_at = remote_updated_at
            existing.local_event_id = local_event_id
            self.db.commit()
            self.db.refresh(existing)
            return existing

        conflict = GoogleCalendarConflict(
            user_id=user_id,
            connection_id=connection_id,
            local_event_id=local_event_id,
            google_event_id=google_event_id,
            google_calendar_id=google_calendar_id,
            conflict_type=conflict_type,
            status="PENDING",
            local_snapshot=local_snapshot,
            remote_snapshot=remote_snapshot,
            remote_etag=remote_etag,
            remote_updated_at=remote_updated_at,
        )
        self.db.add(conflict)
        self.db.commit()
        self.db.refresh(conflict)
        return conflict

    def get_conflicts_by_user(self, user_id: uuid.UUID, status: Optional[str] = None) -> List[GoogleCalendarConflict]:
        conds = [GoogleCalendarConflict.user_id == user_id]
        if status:
            conds.append(GoogleCalendarConflict.status == status)
        stmt = select(GoogleCalendarConflict).where(and_(*conds)).order_by(desc(GoogleCalendarConflict.detected_at))
        return list(self.db.execute(stmt).scalars().all())

    def get_conflict_by_id(self, conflict_id: uuid.UUID, user_id: uuid.UUID) -> Optional[GoogleCalendarConflict]:
        stmt = select(GoogleCalendarConflict).where(
            and_(
                GoogleCalendarConflict.id == conflict_id,
                GoogleCalendarConflict.user_id == user_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def update_conflict_status(
        self,
        conflict: GoogleCalendarConflict,
        status: str,
        resolution_choice: str,
    ) -> GoogleCalendarConflict:
        conflict.status = status
        conflict.resolution_choice = resolution_choice
        conflict.resolved_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(conflict)
        return conflict


