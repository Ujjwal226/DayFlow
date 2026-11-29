import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, rate_limit_expensive
from app.db.session import get_db
from app.models.user import User
from app.schemas.integration import (
    GoogleAuthUrlResponse,
    GoogleOAuthCallbackRequest,
    GoogleCalendarListItem,
    GoogleCalendarConnectionResponse,
    GoogleCalendarSelectRequest,
    GoogleCalendarSyncResponse,
    GoogleCalendarConflictResponse,
    GoogleCalendarConflictResolveRequest,
    EmailDeliveryResponse,
    EmailTestRequest,
    EmailTestResponse,
    AutomationRuleCreate,
    AutomationRuleUpdate,
    AutomationRuleResponse,
    AutomationExecutionResponse,
    InsightsDashboardResponse,
    RecommendationResponse,
)
from app.services.integration_service import (
    GoogleCalendarService,
    AutomationService,
    IntelligenceService,
)
from app.services.email_service import get_email_provider
from app.models.reminder import EmailDelivery

router = APIRouter(prefix="/integrations", tags=["Integrations & Intelligence"])


# ---------------- Google Calendar Endpoints ----------------

@router.get("/google/auth-url", response_model=GoogleAuthUrlResponse)
def get_google_auth_url(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    return service.get_auth_url(current_user.id)


@router.post("/google/callback", response_model=GoogleCalendarConnectionResponse)
def handle_google_oauth_callback(
    payload: GoogleOAuthCallbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    try:
        return service.handle_oauth_callback(payload.code, payload.state, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/google/connection", response_model=Optional[GoogleCalendarConnectionResponse])
def get_google_connection(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    return service.get_connection(current_user.id)


@router.get("/google/calendars", response_model=List[GoogleCalendarListItem])
def list_google_calendars(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    try:
        return service.list_calendars(current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/google/select-calendar", response_model=GoogleCalendarConnectionResponse)
def select_google_calendar(
    payload: GoogleCalendarSelectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    try:
        return service.select_calendar(current_user.id, payload.calendar_id, payload.calendar_name)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/google/sync",
    response_model=GoogleCalendarSyncResponse,
    dependencies=[Depends(rate_limit_expensive(action="google_calendar_sync"))],
)
def sync_google_calendar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    return service.sync_calendar(current_user.id)


@router.delete("/google/disconnect", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_google_calendar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    service.disconnect(current_user.id)


@router.get("/google/conflicts", response_model=List[GoogleCalendarConflictResponse])
def list_google_calendar_conflicts(
    status: Optional[str] = Query("PENDING"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    conflicts = service.list_conflicts(current_user.id, status=status)
    import json
    return [
        GoogleCalendarConflictResponse(
            id=c.id,
            connection_id=c.connection_id,
            local_event_id=c.local_event_id,
            google_event_id=c.google_event_id,
            google_calendar_id=c.google_calendar_id,
            conflict_type=c.conflict_type,
            status=c.status,
            resolution_choice=c.resolution_choice,
            local_snapshot=json.loads(c.local_snapshot) if isinstance(c.local_snapshot, str) else c.local_snapshot,
            remote_snapshot=json.loads(c.remote_snapshot) if isinstance(c.remote_snapshot, str) else c.remote_snapshot,
            remote_etag=c.remote_etag,
            remote_updated_at=c.remote_updated_at,
            detected_at=c.detected_at,
            resolved_at=c.resolved_at,
        )
        for c in conflicts
    ]


@router.post("/google/conflicts/{conflict_id}/resolve", status_code=status.HTTP_200_OK)
def resolve_google_calendar_conflict(
    conflict_id: uuid.UUID,
    payload: GoogleCalendarConflictResolveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = GoogleCalendarService(db)
    try:
        service.resolve_conflict(
            user_id=current_user.id,
            conflict_id=conflict_id,
            resolution=payload.resolution,
            merged_data=payload.merged_data,
        )
        return {"status": "SUCCESS", "message": f"Conflict resolved with {payload.resolution}"}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))



# ---------------- Email Reliability & Delivery Endpoints ----------------

@router.get("/email/deliveries", response_model=List[EmailDeliveryResponse])
def get_user_email_deliveries(
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deliveries = db.query(EmailDelivery).filter(
        EmailDelivery.user_id == current_user.id
    ).order_by(EmailDelivery.created_at.desc()).limit(limit).all()

    return [
        EmailDeliveryResponse(
            id=d.id,
            recipient_email=d.recipient_email,
            subject=d.subject,
            status=d.status,
            attempts=d.attempts,
            last_attempt_at=d.last_attempt_at,
            next_retry_at=d.next_retry_at,
            error_message=d.error_message,
            created_at=d.created_at,
        )
        for d in deliveries
    ]


@router.post("/email/test", response_model=EmailTestResponse)
def send_test_email(
    payload: EmailTestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    provider = get_email_provider()
    provider_name = provider.__class__.__name__

    # Record outbox delivery
    delivery = EmailDelivery(
        user_id=current_user.id,
        recipient_email=payload.recipient_email,
        subject=payload.subject or "DayFlow Test Notification",
        body=payload.body or "Verification test from DayFlow",
        status="PENDING",
    )
    db.add(delivery)
    db.commit()
    db.refresh(delivery)

    try:
        # Use provider to send test notification
        provider.send_reminder_email(
            to_email=payload.recipient_email,
            display_name=current_user.name or "DayFlow User",
            title=payload.subject or "DayFlow Test",
            description=payload.body,
        )
        delivery.status = "SENT"
        delivery.attempts = 1
        db.commit()
        return EmailTestResponse(
            success=True,
            message="Test email dispatched successfully",
            provider=provider_name,
        )
    except Exception as e:
        delivery.status = "FAILED"
        delivery.attempts = 1
        delivery.error_message = str(e)
        db.commit()
        return EmailTestResponse(
            success=False,
            message=f"Delivery attempt failed: {str(e)}",
            provider=provider_name,
        )


# ---------------- Automation Engine Endpoints ----------------

@router.get("/automations", response_model=List[AutomationRuleResponse])
def get_user_automation_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = AutomationService(db)
    return service.get_user_rules(current_user.id)


@router.post("/automations", response_model=AutomationRuleResponse, status_code=status.HTTP_201_CREATED)
def create_automation_rule(
    payload: AutomationRuleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = AutomationService(db)
    return service.create_rule(current_user.id, payload)


@router.patch("/automations/{rule_id}", response_model=AutomationRuleResponse)
def update_automation_rule(
    rule_id: uuid.UUID,
    payload: AutomationRuleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = AutomationService(db)
    updated = service.update_rule(current_user.id, rule_id, payload)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found")
    return updated


@router.delete("/automations/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_automation_rule(
    rule_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = AutomationService(db)
    if not service.delete_rule(current_user.id, rule_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation rule not found")


@router.get("/automations/executions", response_model=List[AutomationExecutionResponse])
def get_automation_executions(
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = AutomationService(db)
    return service.get_user_executions(current_user.id, limit)


# ---------------- Intelligence & Insights Endpoints ----------------

@router.get(
    "/insights/dashboard",
    response_model=InsightsDashboardResponse,
    dependencies=[Depends(rate_limit_expensive(action="insights_dashboard"))],
)
def get_insights_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = IntelligenceService(db)
    return service.get_dashboard_insights(current_user.id)


@router.post("/insights/recommendations/{rec_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_recommendation(
    rec_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = IntelligenceService(db)
    if not service.dismiss_recommendation(current_user.id, rec_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not found")
