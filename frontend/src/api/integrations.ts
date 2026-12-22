import { apiClient } from './client';

export interface GoogleAuthUrlResponse {
  auth_url: string;
  state: string;
}

export interface GoogleCalendarConnection {
  id: string;
  google_email: string;
  selected_calendar_id?: string;
  selected_calendar_name?: string;
  sync_enabled: boolean;
  last_synced_at?: string;
  last_sync_status: string;
  last_sync_error?: string;
  created_at: string;
  updated_at: string;
}

export interface GoogleCalendarItem {
  id: string;
  summary: string;
  description?: string;
  primary?: boolean;
  timeZone?: string;
}

export interface GoogleSyncResult {
  status: string;
  synced_events_count: number;
  pulled_from_google: number;
  pushed_to_google: number;
  conflicts_detected?: number;
  errors: string[];
}

export interface GoogleCalendarConflict {
  id: string;
  connection_id: string;
  local_event_id?: string;
  google_event_id: string;
  google_calendar_id: string;
  conflict_type: string;
  status: string;
  resolution_choice?: string;
  local_snapshot: Record<string, unknown>;
  remote_snapshot: Record<string, unknown>;
  remote_etag?: string;
  remote_updated_at?: string;
  detected_at: string;
  resolved_at?: string;
}

export interface EmailDeliveryRecord {
  id: string;
  recipient_email: string;
  subject: string;
  status: string;
  attempts: number;
  last_attempt_at?: string;
  next_retry_at?: string;
  error_message?: string;
  created_at: string;
}

export interface AutomationConditionItem {
  field: string;
  operator: string;
  value: string | number | boolean;
}

export interface AutomationConditionGroup {
  logical_operator: 'AND' | 'OR';
  conditions: AutomationConditionItem[];
}

export type AutomationCondition = AutomationConditionItem | AutomationConditionGroup;

export interface AutomationAction {
  action_type: string;
  params: Record<string, unknown>;
}

export interface AutomationRule {
  id: string;
  user_id: string;
  name: string;
  description?: string;
  is_active: boolean;
  trigger_type: string;
  trigger_config: Record<string, unknown>;
  conditions: AutomationCondition[];
  actions: AutomationAction[];
  last_triggered_at?: string;
  execution_count: number;
  created_at: string;
  updated_at: string;
}

export interface AutomationExecution {
  id: string;
  rule_id: string;
  trigger_event: string;
  dedup_key?: string;
  status: string;
  action_results: Record<string, string | number | boolean>[];
  error_message?: string;
  execution_time_ms: number;
  created_at: string;
}

export interface CalendarWorkloadItem {
  date: string;
  total_events: number;
  scheduled_minutes: number;
  overlapping_event_count: number;
}

export interface GoalVelocityItem {
  goal_id: string;
  goal_title: string;
  current_progress: number;
  target_date?: string;
  velocity_per_week: number;
  estimated_completion_date?: string;
  is_at_risk: boolean;
  status: string;
}

export interface ProductivityOverview {
  completion_rate: number;
  total_completed: number;
  total_created: number;
  overdue_count: number;
  overdue_rate: number;
  total_focus_minutes: number;
  avg_focus_session_duration: number;
  focus_sessions_count: number;
  focus_completion_rate?: number;
  completed_focus_sessions?: number;
  abandoned_focus_sessions?: number;
  calendar_workload_daily?: CalendarWorkloadItem[];
  calendar_workload_weekly_hours?: number;
  goal_velocities?: GoalVelocityItem[];
  active_goals_count: number;
  avg_goal_progress: number;
  daily_trends: {
    date: string;
    tasks_completed: number;
    tasks_overdue: number;
    focus_minutes: number;
  }[];
  category_distribution: {
    category_id?: string;
    category_name: string;
    color?: string;
    completed_tasks: number;
  }[];
}

export interface FinancialInsight {
  currency: string;
  monthly_spending: number;
  previous_month_spending: number;
  spending_change_pct: number;
  monthly_income: number;
  savings_rate_pct: number;
  top_spending_category?: string;
  top_category_amount: number;
}

export interface Recommendation {
  id: string;
  category: string;
  title: string;
  explanation: string;
  evidence: string;
  suggested_action: string;
  priority: string;
  is_dismissed: boolean;
  is_completed: boolean;
  created_at: string;
}

export interface InsightsDashboardData {
  productivity: ProductivityOverview;
  finance: FinancialInsight[];
  recommendations: Recommendation[];
}

export const integrationsApi = {
  // Google Calendar
  getGoogleAuthUrl: async (): Promise<GoogleAuthUrlResponse> => {
    const res = await apiClient.get('/api/v1/integrations/google/auth-url');
    return res.data;
  },
  submitGoogleCallback: async (code: string, state: string): Promise<GoogleCalendarConnection> => {
    const res = await apiClient.post('/api/v1/integrations/google/callback', { code, state });
    return res.data;
  },
  getGoogleConnection: async (): Promise<GoogleCalendarConnection | null> => {
    const res = await apiClient.get('/api/v1/integrations/google/connection');
    return res.data;
  },
  listGoogleCalendars: async (): Promise<GoogleCalendarItem[]> => {
    const res = await apiClient.get('/api/v1/integrations/google/calendars');
    return res.data;
  },
  selectGoogleCalendar: async (calendar_id: string, calendar_name?: string): Promise<GoogleCalendarConnection> => {
    const res = await apiClient.post('/api/v1/integrations/google/select-calendar', { calendar_id, calendar_name });
    return res.data;
  },
  syncGoogleCalendar: async (): Promise<GoogleSyncResult> => {
    const res = await apiClient.post('/api/v1/integrations/google/sync');
    return res.data;
  },
  disconnectGoogleCalendar: async (): Promise<void> => {
    await apiClient.delete('/api/v1/integrations/google/disconnect');
  },
  listGoogleConflicts: async (status = 'PENDING'): Promise<GoogleCalendarConflict[]> => {
    const res = await apiClient.get('/api/v1/integrations/google/conflicts', { params: { status } });
    return res.data;
  },
  resolveGoogleConflict: async (conflictId: string, resolution: string, mergedData?: Record<string, unknown>): Promise<void> => {
    await apiClient.post(`/api/v1/integrations/google/conflicts/${conflictId}/resolve`, { resolution, merged_data: mergedData });
  },

  // Email Deliveries
  getEmailDeliveries: async (limit = 50): Promise<EmailDeliveryRecord[]> => {
    const res = await apiClient.get('/api/v1/integrations/email/deliveries', { params: { limit } });
    return res.data;
  },
  sendTestEmail: async (recipient_email: string, subject?: string, body?: string): Promise<{ success: boolean; message: string; provider: string }> => {
    const res = await apiClient.post('/api/v1/integrations/email/test', { recipient_email, subject, body });
    return res.data;
  },

  // Automations
  getAutomationRules: async (): Promise<AutomationRule[]> => {
    const res = await apiClient.get('/api/v1/integrations/automations');
    return res.data;
  },
  createAutomationRule: async (rule: Partial<AutomationRule>): Promise<AutomationRule> => {
    const res = await apiClient.post('/api/v1/integrations/automations', rule);
    return res.data;
  },
  updateAutomationRule: async (id: string, rule: Partial<AutomationRule>): Promise<AutomationRule> => {
    const res = await apiClient.patch(`/api/v1/integrations/automations/${id}`, rule);
    return res.data;
  },
  deleteAutomationRule: async (id: string): Promise<void> => {
    await apiClient.delete(`/api/v1/integrations/automations/${id}`);
  },
  getAutomationExecutions: async (limit = 50): Promise<AutomationExecution[]> => {
    const res = await apiClient.get('/api/v1/integrations/automations/executions', { params: { limit } });
    return res.data;
  },

  // Insights & Intelligence
  getInsightsDashboard: async (): Promise<InsightsDashboardData> => {
    const res = await apiClient.get('/api/v1/integrations/insights/dashboard');
    return res.data;
  },
  dismissRecommendation: async (id: string): Promise<void> => {
    await apiClient.post(`/api/v1/integrations/insights/recommendations/${id}/dismiss`);
  },
};
