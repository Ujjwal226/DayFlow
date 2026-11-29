import logging
import uuid
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

logger = logging.getLogger("dayflow.events")


def emit_event(
    db: Session,
    trigger_type: str,
    user_id: uuid.UUID,
    event_context: Dict[str, Any],
    dedup_key: Optional[str] = None,
) -> int:
    """Dispatches a domain event to the AutomationService engine safely with error isolation."""
    try:
        from app.services.integration_service import AutomationService
        service = AutomationService(db)
        return service.trigger_event(
            trigger_type=trigger_type,
            event_context=event_context,
            user_id=user_id,
            dedup_key=dedup_key,
        )
    except Exception as e:
        logger.error("Failed to process automated event %s for user %s: %s", trigger_type, user_id, str(e))
        return 0
