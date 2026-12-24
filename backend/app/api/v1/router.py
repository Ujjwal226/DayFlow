from fastapi import APIRouter, Depends
from app.api.dependencies import rate_limit_authenticated
from app.api.v1.endpoints.activity_logs import router as activity_logs_router
from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.calendar import router as calendar_router
from app.api.v1.endpoints.categories import router as categories_router
from app.api.v1.endpoints.dashboard import router as dashboard_router
from app.api.v1.endpoints.focus import router as focus_router
from app.api.v1.endpoints.goals import router as goals_router
from app.api.v1.endpoints.finance import router as finance_router
from app.api.v1.endpoints.integration import router as integration_router
from app.api.v1.endpoints.internal import router as internal_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.notes import router as notes_router
from app.api.v1.endpoints.notification_preferences import router as notification_preferences_router
from app.api.v1.endpoints.notifications import router as notifications_router
from app.api.v1.endpoints.projects import router as projects_router
from app.api.v1.endpoints.recurring_tasks import router as recurring_tasks_router
from app.api.v1.endpoints.reminders import router as reminders_router
from app.api.v1.endpoints.subtasks import router as subtasks_router
from app.api.v1.endpoints.tags import router as tags_router
from app.api.v1.endpoints.tasks import router as tasks_router

api_v1_router = APIRouter()

# 1. Exempt Monitoring & Public/Self-Governing Endpoints
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(internal_router)

# 2. Fully Protected Authenticated Routers with Method-Aware Rate Limiting
# (Reads: 300 req/min, Writes: 120 req/min, with nested Expensive overrides where applied)
auth_rate_limit = [Depends(rate_limit_authenticated())]

api_v1_router.include_router(calendar_router, dependencies=auth_rate_limit)
api_v1_router.include_router(dashboard_router, dependencies=auth_rate_limit)
api_v1_router.include_router(analytics_router)  # Has router-level rate_limit_expensive (20 req/min)
api_v1_router.include_router(activity_logs_router, dependencies=auth_rate_limit)
api_v1_router.include_router(notes_router, dependencies=auth_rate_limit)
api_v1_router.include_router(projects_router, dependencies=auth_rate_limit)
api_v1_router.include_router(recurring_tasks_router, dependencies=auth_rate_limit)
api_v1_router.include_router(categories_router, dependencies=auth_rate_limit)
api_v1_router.include_router(tags_router, dependencies=auth_rate_limit)
api_v1_router.include_router(tasks_router, dependencies=auth_rate_limit)
api_v1_router.include_router(subtasks_router, dependencies=auth_rate_limit)
api_v1_router.include_router(reminders_router, dependencies=auth_rate_limit)
api_v1_router.include_router(notifications_router, dependencies=auth_rate_limit)
api_v1_router.include_router(notification_preferences_router, dependencies=auth_rate_limit)
api_v1_router.include_router(focus_router, dependencies=auth_rate_limit)
api_v1_router.include_router(goals_router, dependencies=auth_rate_limit)
api_v1_router.include_router(finance_router, dependencies=auth_rate_limit)
api_v1_router.include_router(integration_router, dependencies=auth_rate_limit)
