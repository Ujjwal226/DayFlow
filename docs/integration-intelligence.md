# DayFlow — Stage 5: Integration & Intelligence Architecture

## 1. Overview

Stage 5 connects DayFlow's existing productivity and personal finance modules into a cohesive, intelligent platform with bidirectional Google Calendar synchronization, dependable email delivery with transactional outbox semantics, an extensible rules-based workflow automation engine, and deterministic productivity and financial intelligence insights.

---

## 2. Google OAuth 2.0 & Calendar Synchronization

### 2.1 OAuth 2.0 Architecture
- **Authorization URL Generation**: The backend generates an official Google OAuth consent URL requesting scopes `https://www.googleapis.com/auth/calendar` and `https://www.googleapis.com/auth/userinfo.email`.
- **CSRF State Protection**: The `state` parameter contains user identity, a cryptographic random nonce, and creation timestamp encrypted via AES-128-CBC/HMAC-SHA256 (Fernet). The callback verifies the decrypted payload against the authenticated session user to block CSRF and cross-tenant callback attacks. State tokens expire after 15 minutes.
- **Token Storage**: Access tokens and refresh tokens are encrypted at rest using `app.core.encryption.encrypt_secret()`. Tokens are never logged or returned in plain text via API responses.
- **Token Rotation & Refresh**: When the access token is within 5 minutes of expiration, `GoogleCalendarService.refresh_access_token_if_needed()` contacts Google's token endpoint using the encrypted refresh token to obtain a fresh access token without interrupting user workflows.
- **Remote Revocation on Disconnect**: Calling `DELETE /api/v1/integrations/google/disconnect` issues an HTTP POST to `https://oauth2.googleapis.com/revoke?token=...` with a 5-second timeout to invalidate the grant on Google's servers before deleting the local database connection. If Google's endpoint fails or times out, local disconnect completes safely and the failure is logged.

### 2.2 Bidirectional Synchronization
- **DayFlow &rarr; Google**: Local events without mappings or with hash changes are pushed to Google Calendar using Google Calendar v3 API endpoints (`POST` / `PATCH`).
- **Google &rarr; DayFlow**: Events modified or created in Google Calendar are pulled, mapped, and stored as DayFlow `CalendarEvent` instances. Deleted events in Google (`status: cancelled`) trigger removal or unlinking of the corresponding local event.
- **Incremental Sync with Full Sync Fallback**: `syncToken` parameters optimize incremental updates. If Google returns HTTP 410 (sync token expired), the service executes a controlled full synchronization resync without creating duplicate local events.
- **Atomic Concurrency Protection**: Multi-worker synchronization locking is enforced via PostgreSQL atomic row-level update queries:
  ```sql
  UPDATE google_calendar_connections
  SET last_sync_status = 'SYNCING', updated_at = :now
  WHERE id = :id AND (last_sync_status != 'SYNCING' OR updated_at < :stale_threshold OR updated_at IS NULL)
  ```
  If another worker is currently synchronizing, the sync request returns status `LOCKED` with zero modifications. Locks older than 5 minutes are automatically recovered as stale locks.

### 2.3 Conflict Detection and Resolution
When an event has unpushed local changes (`mapping.last_synced_hash != calculate_event_hash(ev)`) AND the remote Google event ETag has simultaneously changed from `mapping.etag`, a conflict is logged instead of silently overwriting:
- **Model**: `GoogleCalendarConflict` stored in `google_calendar_conflicts` table (migration `a1b2c3d4e5f6`).
- **Conflict Types**:
  - `MODIFIED_BOTH`: Local event and remote Google event modified concurrently.
  - `MODIFIED_LOCAL_DELETED_REMOTE`: Local event was modified while the Google event was cancelled/deleted remotely.
- **Endpoints**:
  - `GET /api/v1/integrations/google/conflicts`: Lists pending or resolved conflicts for the authenticated user.
  - `POST /api/v1/integrations/google/conflicts/{id}/resolve`: Resolves a conflict using one of three strategies:
    1. `KEEP_LOCAL`: Preserves the local DayFlow event and overwrites Google Calendar.
    2. `KEEP_GOOGLE`: Updates the local DayFlow event with the Google Calendar snapshot.
    3. `MERGE`: Takes explicit user-provided merged fields (`title`, `description`, `location`) and updates both DayFlow and Google Calendar.

---

## 3. Email Delivery & Reliability

### 3.1 Transactional Outbox Pattern
- Notifications destined for email are queued as `EmailDelivery` records in the database with status `PENDING`.
- Processing is performed by `ReminderSchedulerService.process_pending_emails()`.
- **Atomic Worker Claiming**: In PostgreSQL, queries use `FOR UPDATE SKIP LOCKED` to allow multiple background workers to claim distinct delivery records concurrently without duplicate dispatch.
- **Worker Crash & Abandoned Delivery Recovery**: `recover_abandoned_email_deliveries(stale_threshold)` queries for deliveries stuck in `PROCESSING` status older than 5 minutes and safely resets them to `PENDING` with immediate retry eligibility.

### 3.2 Error Classification & Exponential Backoff
- **Permanent Failures**: `SMTPAuthenticationError`, `SMTPRecipientsRefused`, and `SMTPSenderRefused` immediately transition the record to `FAILED` with sanitized error messages (passwords masked as `******`). No further retries are attempted.
- **Transient Failures**: Network timeouts, connection drops, and 4xx status codes schedule exponential retry: `next_retry_at = now + 2 ** attempts * 60` seconds up to `MAX_EMAIL_ATTEMPTS = 5`.

### 3.3 Responsive Templates & Multipart MIME
- `app.services.email_templates.build_responsive_email_html()` compiles DayFlow-branded HTML with safe HTML escaping (`html.escape`), responsive CSS, dark/light mode compatibility, metadata tables, and primary call-to-action buttons.
- `SMTPEmailProvider` composes RFC 2046 `MIMEMultipart("alternative")` payloads containing both plaintext and HTML alternatives.

---

## 4. Workflow Automation Engine

### 4.1 Models & Schemas
- `AutomationRule`: Stores user-configured rules with `trigger_type`, `trigger_config`, `conditions`, and `actions`.
- `AutomationExecution`: Audit history logging execution duration in milliseconds, trigger event, dedup key, status (`RUNNING`, `SUCCESS`, `FAILED`, `SKIPPED`), and action results.
  - **Durable Concurrency Idempotency**: Protected by a partial unique index on `(rule_id, dedup_key) WHERE dedup_key IS NOT NULL` (migration `d5e6f7a8b9c0`).
  - **Two-Phase Concurrency Claim**: Parallel workers claim execution via `IntegrationRepository.claim_automation_execution()` using nested savepoints before executing external side effects. If a duplicate claim occurs, competing workers are gracefully suppressed without double execution or unhandled 500 errors. Multiple executions with `NULL` dedup keys remain supported for non-deduplicated triggers.
  - **Stage 6B.2 Scheduler Leadership**: Evaluated periodically by the elected PostgreSQL scheduler leader runner (`app.core.scheduler_runner`). Non-leaders avoid running background automations to minimize database query contention.

### 4.2 Complete Catalogue of 22 Triggers

| Category | Trigger Type | Emitting Service Method | Event Context |
|---|---|---|---|
| **Tasks** | `TASK_CREATED` | `TaskService.create_task` | `task_id`, `title`, `priority`, `status`, `category_id`, `project_id` |
| | `TASK_COMPLETED` | `TaskService.update_task` | `task_id`, `title`, `priority`, `status`, `completed_at` |
| | `TASK_STATUS_CHANGED` | `TaskService.update_task` | `task_id`, `title`, `old_status`, `new_status`, `priority` |
| | `TASK_OVERDUE` | `SchedulerService.check_overdue_tasks` | `task_id`, `title`, `due_date`, `priority` |
| | `TASK_DUE_SOON` | `SchedulerService.check_upcoming_tasks` | `task_id`, `title`, `due_date`, `priority` |
| **Calendar** | `CALENDAR_EVENT_CREATED` | `CalendarEventService.create_event` | `event_id`, `title`, `start_time`, `end_time` |
| | `CALENDAR_EVENT_UPDATED` | `CalendarEventService.update_event` | `event_id`, `title`, `start_time`, `end_time` |
| | `CALENDAR_EVENT_APPROACHING`| `SchedulerService.check_approaching_events` | `event_id`, `title`, `start_time`, `minutes_until` |
| **Goals** | `GOAL_COMPLETED` | `GoalService.update_goal` | `goal_id`, `title`, `category`, `completed_at` |
| | `MILESTONE_COMPLETED` | `GoalService.update_milestone` | `milestone_id`, `goal_id`, `title`, `progress` |
| | `GOAL_DEADLINE_APPROACHING` | `SchedulerService.check_goal_deadlines` | `goal_id`, `title`, `target_date`, `days_remaining` |
| | `GOAL_AT_RISK` | `SchedulerService.evaluate_goal_health` | `goal_id`, `title`, `target_date`, `current_progress`, `velocity` |
| **Finance** | `BUDGET_THRESHOLD_REACHED` | `SchedulerService.process_budget_notifications` | `budget_id`, `category_id`, `threshold`, `currency`, `spent` |
| | `BUDGET_EXCEEDED` | `SchedulerService.process_budget_notifications` | `budget_id`, `category_id`, `threshold`, `currency`, `spent` |
| | `SAVINGS_GOAL_COMPLETED` | `FinanceService.update_savings_goal` | `goal_id`, `name`, `current_amount`, `target_amount` |
| | `RECURRING_TRANSACTION_GENERATED` | `FinanceService.process_recurring_transactions` | `transaction_id`, `amount`, `currency`, `category_id` |
| **Focus** | `FOCUS_SESSION_COMPLETED` | `FocusService.complete_session` | `session_id`, `duration_minutes`, `task_id` |
| | `DAILY_FOCUS_TARGET_REACHED` | `SchedulerService.check_focus_targets` | `target_minutes`, `completed_minutes`, `date` |
| **Schedule** | `SCHEDULED` | `SchedulerService.run_periodic_automations` | `scheduled_at`, `interval` |
| | `DAILY_SCHEDULE` | `SchedulerService.run_daily_automations` | `scheduled_at`, `date` |
| | `WEEKLY_SCHEDULE` | `SchedulerService.run_weekly_automations` | `scheduled_at`, `week_number` |
| | `MONTHLY_SCHEDULE` | `SchedulerService.run_monthly_automations` | `scheduled_at`, `month` |

### 4.3 Condition Evaluation & AND/OR Condition Groups
Conditions can be flat or grouped using logical operators:
```json
[
  {
    "logical_operator": "AND",
    "conditions": [
      {"field": "priority", "operator": "EQUALS", "value": "URGENT"},
      {"field": "status", "operator": "NOT_EQUALS", "value": "COMPLETED"}
    ]
  }
]
```
- Supported Operators: `EQUALS`, `NOT_EQUALS`, `GREATER_THAN`, `LESS_THAN`, `CONTAINS`.
- Logical Operators: `"AND"` (all conditions must match) and `"OR"` (any condition matching satisfies the group).

### 4.4 Catalogue of 9 Automation Actions

| Action Type | Backing Service Execution | Effect |
|---|---|---|
| `CREATE_NOTIFICATION` | `NotificationRepository.create_notification` | Dispatches in-app notification to user notification center |
| `SEND_EMAIL` | `NotificationRepository.create_email_delivery` | Queues email outbox record for transactional dispatch |
| `CREATE_TASK` | `TaskRepository.create_task` | Instantiates a new task with configured priority and title |
| `UPDATE_TASK_PRIORITY` | `TaskRepository.update_task` | Safely updates priority of context task (`LOW`, `MEDIUM`, `HIGH`, `URGENT`) |
| `UPDATE_TASK_STATUS` | `TaskRepository.update_task` | Updates status (`TODO`, `IN_PROGRESS`, `COMPLETED`) |
| `ADD_TASK_TO_PROJECT` | `TaskRepository.update_task` | Associates context task with specified `project_id` container |
| `CREATE_REMINDER` | `ReminderRepository.create_reminder` | Schedules an upcoming reminder |
| `CREATE_CALENDAR_EVENT`| `CalendarEventRepository.create_event` | Schedules a calendar event block |
| `ADD_NOTE` | `NoteRepository.create_note` | Creates a follow-up reference note |

### 4.5 Execution Safety & Idempotency
- **Deduplication**: `has_execution_record(rule_id, dedup_key)` checks `automation_executions` table before executing to guarantee idempotent processing.
- **Runaway Prevention**: Max actions per rule execution capped at 10.
- **Resource Ownership**: Operations strictly enforce `user_id` ownership on all target entities.

---

## 5. Productivity & Financial Intelligence

### 5.1 Calendar Workload & Overlap Analysis
- **7-day Workload**: Daily breakdown of scheduled minutes and event count over the next 7 days.
- **Weekly Total**: Total scheduled hours calculated as `round(total_minutes / 60.0, 1)`.
- **Pairwise Overlap Detection**: Algorithm checks `(start_a < end_b) and (start_b < end_a)` for scheduled events on the same calendar day, flagging the exact count of conflicting intervals.

### 5.2 Focus Metrics
- **Completion Rate**: `round((completed_sessions / total_sessions) * 100, 1)` including abandoned and incomplete Pomodoro sessions.
- **Totals**: Total focus minutes and average focus session duration.

### 5.3 Goal Velocity & At-Risk Estimation
- **Measured Velocity**: Computes progress percentage gained per week based on historical goal progress and creation timestamp.
- **Estimated Completion**: `projected_date = today + timedelta(days=(remaining_pct / velocity_per_day))`.
- **At-Risk Flagging**: If `target_date` is earlier than the projected completion date, `is_at_risk` is flagged `True`.

### 5.4 Multi-Currency Financial Insights
- **Strict Currency Isolation**: Accounts, transactions, and budgets are partitioned by currency code (USD, EUR, GBP, etc.) without mixing or arbitrary exchange conversion.
- **Month-over-Month Velocity**: Compares current calendar month spending against previous month.
- **Savings Rate**: `round(((monthly_income - monthly_spending) / monthly_income) * 100, 1)`.
- **Voided & Transfer Exclusion**: Excludes `status == 'VOID'` and `is_transfer == True` records from income and expense aggregates.

---

## 6. Environment Configuration

```env
# Google OAuth 2.0
GOOGLE_CLIENT_ID="your-client-id.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET="your-client-secret"
GOOGLE_REDIRECT_URI="http://localhost:5173/settings/integrations"

# Integration Secret Encryption Key (32-byte base64 URL-safe Fernet string)
INTEGRATION_ENCRYPTION_KEY="tVv5F3m9J_X8Pq0kL4r2W7yA1c6E9b8D3f5G7h2J4k8="

# SMTP Email Settings
EMAIL_PROVIDER="smtp" # or "development"
SMTP_HOST="smtp.mailtrap.io"
SMTP_PORT=587
SMTP_USERNAME="smtp-username"
SMTP_PASSWORD="smtp-password"
SMTP_USE_TLS=True
SMTP_USE_SSL=False
```

---

## 7. Database Migrations

- Revision `f6a7b8c9d0e1` (`create_integration_tables.py`):
  1. `google_calendar_connections`
  2. `google_calendar_event_mappings`
  3. `automation_rules`
  4. `automation_executions`
  5. `productivity_recommendations`
- Revision `a1b2c3d4e5f6` (`create_google_calendar_conflicts.py`):
  1. `google_calendar_conflicts` with foreign key to `google_calendar_connections.id`.
- Current Linear Head: `a1b2c3d4e5f6 (head)`.
