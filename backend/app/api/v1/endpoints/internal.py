import secrets
import threading
from typing import Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel

from app.api.dependencies import rate_limit_anonymous
from app.core.config import settings
from app.core.scheduler_runner import scheduler_runner

router = APIRouter(prefix="/internal", tags=["Internal"])

_trigger_lock = threading.Lock()


class SchedulerTriggerResponse(BaseModel):
    status: str
    jobs: Dict[str, int]


def _extract_bearer_token(authorization: Optional[str], x_scheduler_token: Optional[str]) -> Optional[str]:
    if x_scheduler_token:
        return x_scheduler_token.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


@router.post(
    "/scheduler/run",
    response_model=SchedulerTriggerResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_anonymous(max_requests=10, window_minutes=1, action="scheduler_trigger"))],
    summary="Protected External Scheduler Trigger",
    description="Executes all due background jobs once. Requires SCHEDULER_TRIGGER_TOKEN.",
)
def trigger_due_jobs(
    authorization: Optional[str] = Header(default=None),
    x_scheduler_token: Optional[str] = Header(default=None),
) -> SchedulerTriggerResponse:
    expected = settings.SCHEDULER_TRIGGER_TOKEN
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheduler trigger is not configured.",
        )

    provided = _extract_bearer_token(authorization, x_scheduler_token)
    if not provided or not secrets.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing scheduler trigger token.",
        )

    if not _trigger_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scheduler trigger execution is already in progress.",
        )

    try:
        results = scheduler_runner.run_due_jobs_once()
        if results is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Scheduler trigger execution is already in progress.",
            )
        return SchedulerTriggerResponse(status="completed", jobs=results)
    finally:
        _trigger_lock.release()
