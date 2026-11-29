# Database models imported here for Alembic detection and application use
from app.db.session import Base
from app.models.activity_log import ActivityAction, ActivityEntityType, ActivityLog
from app.models.calendar_event import CalendarEvent
from app.models.dashboard_layout import DashboardLayout
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.security_token import SecurityToken, TokenType
from app.models.rate_limit import RateLimitRecord, RateLimitScope
from app.models.category import Category
from app.models.tag import Tag, TaskTag
from app.models.project import Project, ProjectPriority, ProjectStatus
from app.models.recurring_task import RecurrenceFrequency, RecurringTask, RecurringTaskSkip
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.note import Note, NoteTag
from app.models.reminder import Reminder, Notification, EmailDelivery, NotificationPreference
from app.models.focus import FocusSession, FocusPreference
from app.models.goal import (
    Goal,
    GoalCategory,
    GoalType,
    GoalStatus,
    GoalPriority,
    ProgressCalculationMethod,
    PlanningPeriodType,
    GoalTaskLink,
    GoalMilestone,
    PlanningObjective,
    GoalActivity,
)
from app.models.finance import (
    FinancialAccount,
    FinancialAccountType,
    FinancialCategory,
    FinancialCategoryType,
    FinancialTag,
    FinancialTransactionTag,
    FinancialTransfer,
    FinancialTransaction,
    FinancialTransactionType,
    Budget,
    RecurringFinancialTransaction,
    RecurringFrequency,
    RecurringOccurrenceRecord,
    FinancialSavingsGoal,
    FinancialSavingsGoalEntry,
    SavingsGoalStatus,
)
from app.models.integration import (
    GoogleCalendarConnection,
    GoogleCalendarEventMapping,
    GoogleCalendarConflict,
    AutomationRule,
    AutomationExecution,
    ProductivityRecommendation,
)

__all__ = [
    "ActivityAction",
    "ActivityEntityType",
    "ActivityLog",
    "Base",
    "CalendarEvent",
    "DashboardLayout",
    "User",
    "RefreshToken",
    "SecurityToken",
    "TokenType",
    "RateLimitRecord",
    "RateLimitScope",
    "Category",
    "Tag",
    "TaskTag",
    "Project",
    "ProjectPriority",
    "ProjectStatus",
    "RecurrenceFrequency",
    "RecurringTask",
    "RecurringTaskSkip",
    "Task",
    "TaskPriority",
    "TaskStatus",
    "Note",
    "NoteTag",
    "Reminder",
    "Notification",
    "EmailDelivery",
    "NotificationPreference",
    "FocusSession",
    "FocusPreference",
    "Goal",
    "GoalCategory",
    "GoalType",
    "GoalStatus",
    "GoalPriority",
    "ProgressCalculationMethod",
    "PlanningPeriodType",
    "GoalTaskLink",
    "GoalMilestone",
    "PlanningObjective",
    "GoalActivity",
    "FinancialAccount",
    "FinancialCategory",
    "FinancialTag",
    "FinancialTransfer",
    "FinancialTransaction",
    "Budget",
    "RecurringFinancialTransaction",
    "RecurringOccurrenceRecord",
    "FinancialSavingsGoal",
    "FinancialSavingsGoalEntry",
    "GoogleCalendarConnection",
    "GoogleCalendarEventMapping",
    "GoogleCalendarConflict",
    "AutomationRule",
    "AutomationExecution",
    "ProductivityRecommendation",
]
