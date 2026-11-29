import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


# ---------------- Google Calendar Schemas ----------------

class GoogleAuthUrlResponse(BaseModel):
    auth_url: str
    state: str


class GoogleOAuthCallbackRequest(BaseModel):
    code: str
    state: str


class GoogleCalendarListItem(BaseModel):
    id: str
    summary: str
    description: Optional[str] = None
    primary: Optional[bool] = False
    timeZone: Optional[str] = None


class GoogleCalendarConnectionResponse(BaseModel):
    id: uuid.UUID
    google_email: str
    selected_calendar_id: Optional[str] = None
    selected_calendar_name: Optional[str] = None
    sync_enabled: bool
    last_synced_at: Optional[datetime] = None
    last_sync_status: str
    last_sync_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class GoogleCalendarSelectRequest(BaseModel):
    calendar_id: str
    calendar_name: Optional[str] = None


class GoogleCalendarSyncResponse(BaseModel):
    status: str
    synced_events_count: int
    pulled_from_google: int
    pushed_to_google: int
    conflicts_detected: int = 0
    errors: List[str] = Field(default_factory=list)


class GoogleCalendarConflictResponse(BaseModel):
    id: uuid.UUID
    connection_id: uuid.UUID
    local_event_id: Optional[uuid.UUID] = None
    google_event_id: str
    google_calendar_id: str
    conflict_type: str
    status: str
    resolution_choice: Optional[str] = None
    local_snapshot: Dict[str, Any]
    remote_snapshot: Dict[str, Any]
    remote_etag: Optional[str] = None
    remote_updated_at: Optional[datetime] = None
    detected_at: datetime
    resolved_at: Optional[datetime] = None


class GoogleCalendarConflictResolveRequest(BaseModel):
    resolution: str  # "KEEP_LOCAL", "KEEP_GOOGLE", "MERGE"
    merged_data: Optional[Dict[str, Any]] = None  # Used when resolution == "MERGE"



# ---------------- Email Outbox Schemas ----------------

class EmailDeliveryResponse(BaseModel):
    id: uuid.UUID
    recipient_email: str
    subject: str
    status: str
    attempts: int
    last_attempt_at: Optional[datetime] = None
    next_retry_at: Optional[datetime] = None
    error_message: Optional[str] = None
    created_at: datetime


class EmailTestRequest(BaseModel):
    recipient_email: str
    subject: Optional[str] = "DayFlow Test Notification"
    body: Optional[str] = "This is a verification test message from DayFlow."


class EmailTestResponse(BaseModel):
    success: bool
    message: str
    provider: str


# ---------------- Automation Engine Schemas ----------------

class AutomationConditionItem(BaseModel):
    field: str  # e.g. "priority", "status", "category_id", "progress", "amount", "title"
    operator: str  # "EQUALS", "NOT_EQUALS", "GREATER_THAN", "LESS_THAN", "CONTAINS"
    value: Any


class AutomationConditionGroup(BaseModel):
    logical_operator: str = "AND"  # "AND" | "OR"
    conditions: List["AutomationConditionItem"] = Field(default_factory=list)


class AutomationConditionSchema(BaseModel):
    field: Optional[str] = None
    operator: Optional[str] = None
    value: Optional[Any] = None
    # Support grouping directly inside or through list
    logical_operator: Optional[str] = None
    conditions: Optional[List["AutomationConditionItem"]] = None


class AutomationActionSchema(BaseModel):
    action_type: str  # "CREATE_NOTIFICATION", "SEND_EMAIL", "CREATE_TASK", "UPDATE_TASK_PRIORITY", "UPDATE_TASK_STATUS", "ADD_TASK_TO_PROJECT", "CREATE_REMINDER", "CREATE_CALENDAR_EVENT", "ADD_NOTE"
    params: Dict[str, Any] = Field(default_factory=dict)


class AutomationRuleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = None
    is_active: bool = True
    trigger_type: str
    trigger_config: Dict[str, Any] = Field(default_factory=dict)
    conditions: List[Union[AutomationConditionGroup, AutomationConditionItem, AutomationConditionSchema, Dict[str, Any]]] = Field(default_factory=list)
    actions: List[AutomationActionSchema] = Field(default_factory=list)


class AutomationRuleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = None
    is_active: Optional[bool] = None
    trigger_type: Optional[str] = None
    trigger_config: Optional[Dict[str, Any]] = None
    conditions: Optional[List[Union[AutomationConditionGroup, AutomationConditionItem, AutomationConditionSchema, Dict[str, Any]]]] = None
    actions: Optional[List[AutomationActionSchema]] = None


class AutomationRuleResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: Optional[str] = None
    is_active: bool
    trigger_type: str
    trigger_config: Dict[str, Any]
    conditions: List[Dict[str, Any]]
    actions: List[AutomationActionSchema]
    last_triggered_at: Optional[datetime] = None
    execution_count: int
    created_at: datetime
    updated_at: datetime


class AutomationExecutionResponse(BaseModel):
    id: uuid.UUID
    rule_id: uuid.UUID
    trigger_event: str
    dedup_key: Optional[str] = None
    status: str
    action_results: List[Dict[str, Any]]
    error_message: Optional[str] = None
    execution_time_ms: int
    created_at: datetime


# ---------------- Intelligence & Insights Schemas ----------------

class ProductivityTrendPoint(BaseModel):
    date: str
    tasks_completed: int
    tasks_overdue: int
    focus_minutes: int


class CategoryProductivityItem(BaseModel):
    category_id: Optional[str] = None
    category_name: str
    color: Optional[str] = None
    completed_tasks: int


class CalendarWorkloadItem(BaseModel):
    date: str
    total_events: int
    scheduled_minutes: int
    overlapping_event_count: int


class GoalVelocityItem(BaseModel):
    goal_id: uuid.UUID
    goal_title: str
    current_progress: float
    target_date: Optional[date] = None
    velocity_per_week: float  # Measured historical progress points per week
    estimated_completion_date: Optional[str] = None
    is_at_risk: bool
    status: str


class ProductivityInsightsOverview(BaseModel):
    completion_rate: float
    total_completed: int
    total_created: int
    overdue_count: int
    overdue_rate: float
    total_focus_minutes: int
    avg_focus_session_duration: float
    focus_sessions_count: int
    focus_completion_rate: float = 0.0  # Completed vs abandoned/total sessions
    completed_focus_sessions: int = 0
    abandoned_focus_sessions: int = 0
    calendar_workload_daily: List[CalendarWorkloadItem] = Field(default_factory=list)
    calendar_workload_weekly_hours: float = 0.0
    goal_velocities: List[GoalVelocityItem] = Field(default_factory=list)
    active_goals_count: int
    avg_goal_progress: float
    daily_trends: List[ProductivityTrendPoint]
    category_distribution: List[CategoryProductivityItem]


class FinancialInsightOverview(BaseModel):
    currency: str
    monthly_spending: float
    previous_month_spending: float
    spending_change_pct: float
    monthly_income: float
    savings_rate_pct: float
    top_spending_category: Optional[str] = None
    top_category_amount: float = 0.0
    recurring_expenses_total: float = 0.0
    recurring_share_pct: float = 0.0


class RecommendationResponse(BaseModel):
    id: uuid.UUID
    category: str
    title: str
    explanation: str
    evidence: str
    suggested_action: str
    priority: str
    is_dismissed: bool
    is_completed: bool
    created_at: datetime


class InsightsDashboardResponse(BaseModel):
    productivity: ProductivityInsightsOverview
    finance: List[FinancialInsightOverview]
    recommendations: List[RecommendationResponse]

