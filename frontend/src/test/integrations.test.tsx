import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { IntegrationSettingsPage } from '../pages/IntegrationSettingsPage';
import { AutomationsPage } from '../pages/AutomationsPage';
import { InsightsPage } from '../pages/InsightsPage';
import { integrationsApi } from '../api/integrations';

vi.mock('../api/integrations', () => ({
  integrationsApi: {
    getGoogleConnection: vi.fn(),
    getGoogleAuthUrl: vi.fn(),
    submitGoogleCallback: vi.fn(),
    listGoogleCalendars: vi.fn(),
    selectGoogleCalendar: vi.fn(),
    syncGoogleCalendar: vi.fn(),
    disconnectGoogleCalendar: vi.fn(),
    listGoogleConflicts: vi.fn(),
    resolveGoogleConflict: vi.fn(),
    getEmailDeliveries: vi.fn(),
    sendTestEmail: vi.fn(),
    getAutomationRules: vi.fn(),
    createAutomationRule: vi.fn(),
    updateAutomationRule: vi.fn(),
    deleteAutomationRule: vi.fn(),
    getAutomationExecutions: vi.fn(),
    getInsightsDashboard: vi.fn(),
    dismissRecommendation: vi.fn(),
  },
}));

describe('Integration & Intelligence Pages Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders IntegrationSettingsPage and displays connected status and conflicts', async () => {
    vi.mocked(integrationsApi.getGoogleConnection).mockResolvedValue({
      id: 'conn-123',
      google_email: 'user@gmail.com',
      selected_calendar_id: 'primary',
      selected_calendar_name: 'Primary Calendar',
      sync_enabled: true,
      last_sync_status: 'SUCCESS',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });
    vi.mocked(integrationsApi.listGoogleCalendars).mockResolvedValue([
      { id: 'primary', summary: 'Primary Calendar', primary: true },
    ]);
    vi.mocked(integrationsApi.getEmailDeliveries).mockResolvedValue([
      {
        id: 'del-1',
        recipient_email: 'user@example.com',
        subject: 'Welcome to DayFlow',
        status: 'SENT',
        attempts: 1,
        created_at: new Date().toISOString(),
      },
    ]);
    vi.mocked(integrationsApi.listGoogleConflicts).mockResolvedValue([
      {
        id: 'conf-1',
        connection_id: 'conn-123',
        google_event_id: 'g-evt-1',
        google_calendar_id: 'primary',
        conflict_type: 'MODIFIED_BOTH',
        status: 'PENDING',
        local_snapshot: { title: 'Local Meeting Title', description: 'Local details' },
        remote_snapshot: { summary: 'Google Meeting Title', description: 'Google details' },
        detected_at: new Date().toISOString(),
      },
    ]);

    render(
      <MemoryRouter>
        <IntegrationSettingsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Google Calendar Integration')).toBeInTheDocument();
      expect(screen.getByText('user@gmail.com')).toBeInTheDocument();
      expect(screen.getByText('Email Reliability & Outbox Status')).toBeInTheDocument();
      expect(screen.getByText('Welcome to DayFlow')).toBeInTheDocument();
      expect(screen.getByText(/Synchronization Conflicts/)).toBeInTheDocument();
      expect(screen.getByText(/Local Meeting Title/)).toBeInTheDocument();
      expect(screen.getByText(/Google Meeting Title/)).toBeInTheDocument();
    });

    // Test conflict resolution click
    const keepLocalBtn = screen.getByText('Keep DayFlow Version');
    expect(keepLocalBtn).toBeInTheDocument();
    fireEvent.click(keepLocalBtn);
    expect(integrationsApi.resolveGoogleConflict).toHaveBeenCalledWith('conf-1', 'KEEP_LOCAL');
  });

  it('renders AutomationsPage, presets, and supports condition groups', async () => {
    vi.mocked(integrationsApi.getAutomationRules).mockResolvedValue([
      {
        id: 'rule-1',
        user_id: 'user-1',
        name: 'Auto Celebration Rule',
        is_active: true,
        trigger_type: 'TASK_COMPLETED',
        trigger_config: {},
        conditions: [],
        actions: [{ action_type: 'CREATE_NOTIFICATION', params: { title: 'Cheer', message: 'Well done' } }],
        execution_count: 3,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);
    vi.mocked(integrationsApi.getAutomationExecutions).mockResolvedValue([]);

    render(
      <MemoryRouter>
        <AutomationsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Workflow Automation Engine')).toBeInTheDocument();
      expect(screen.getByText('Auto Celebration Rule')).toBeInTheDocument();
      expect(screen.getByText('Cross-Module Automation Presets')).toBeInTheDocument();
      expect(screen.getByText('Overdue Urgency Escalator')).toBeInTheDocument();
      expect(screen.getByText('Goal Risk Alert')).toBeInTheDocument();
      expect(screen.getByText('Budget Exceeded Email Alert')).toBeInTheDocument();
    });

    // Open modal and test condition group toggle
    const createBtn = screen.getByText('Create Rule');
    fireEvent.click(createBtn);

    expect(screen.getByText('Configure Automation Rule')).toBeInTheDocument();
    expect(screen.getByText('Group with Operator')).toBeInTheDocument();
    const groupCheckbox = screen.getByRole('checkbox', { name: /Group with Operator/i });
    fireEvent.click(groupCheckbox);

    // Operator buttons AND / OR appear
    expect(screen.getByRole('button', { name: 'AND' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'OR' })).toBeInTheDocument();
  });

  it('renders InsightsPage with calendar workload, focus completion, and goal velocity', async () => {
    vi.mocked(integrationsApi.getInsightsDashboard).mockResolvedValue({
      productivity: {
        completion_rate: 85.0,
        total_completed: 17,
        total_created: 20,
        overdue_count: 2,
        overdue_rate: 10.0,
        total_focus_minutes: 150,
        avg_focus_session_duration: 25.0,
        focus_sessions_count: 6,
        focus_completion_rate: 75.0,
        completed_focus_sessions: 6,
        abandoned_focus_sessions: 2,
        calendar_workload_weekly_hours: 14.5,
        calendar_workload_daily: [
          { date: '2026-11-13', total_events: 3, scheduled_minutes: 180, overlapping_event_count: 1 },
          { date: '2026-11-14', total_events: 2, scheduled_minutes: 120, overlapping_event_count: 0 },
        ],
        goal_velocities: [
          {
            goal_id: 'goal-1',
            goal_title: 'Ship Stage 5 Deliverables',
            current_progress: 60.0,
            target_date: '2026-11-20',
            velocity_per_week: 15.0,
            estimated_completion_date: '2026-11-19',
            is_at_risk: false,
            status: 'ACTIVE',
          },
          {
            goal_id: 'goal-2',
            goal_title: 'Lagging Milestone Target',
            current_progress: 20.0,
            target_date: '2026-11-15',
            velocity_per_week: 5.0,
            estimated_completion_date: '2026-12-01',
            is_at_risk: true,
            status: 'ACTIVE',
          },
        ],
        active_goals_count: 2,
        avg_goal_progress: 40.0,
        daily_trends: [],
        category_distribution: [],
      },
      finance: [
        {
          currency: 'USD',
          monthly_spending: 450.0,
          previous_month_spending: 400.0,
          spending_change_pct: 12.5,
          monthly_income: 2500.0,
          savings_rate_pct: 82.0,
          top_spending_category: 'Groceries',
          top_category_amount: 200.0,
        },
      ],
      recommendations: [
        {
          id: 'rec-1',
          category: 'PRODUCTIVITY',
          title: 'Review overdue tasks',
          explanation: 'You currently have overdue tasks to address.',
          evidence: '2 overdue tasks',
          suggested_action: 'Update due dates',
          priority: 'HIGH',
          is_dismissed: false,
          is_completed: false,
          created_at: new Date().toISOString(),
        },
      ],
    });

    render(
      <MemoryRouter>
        <InsightsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Productivity & Financial Intelligence')).toBeInTheDocument();
      expect(screen.getByText('85%')).toBeInTheDocument();
      expect(screen.getByText('75%')).toBeInTheDocument();
      expect(screen.getByText('14.5h')).toBeInTheDocument();
      expect(screen.getByText('7-Day Calendar Workload & Overlap Analysis')).toBeInTheDocument();
      expect(screen.getByText('1 overlap(s)')).toBeInTheDocument();
      expect(screen.getByText('Goal Velocity & Projected Completion')).toBeInTheDocument();
      expect(screen.getByText('Ship Stage 5 Deliverables')).toBeInTheDocument();
      expect(screen.getByText('ON TRACK')).toBeInTheDocument();
      expect(screen.getByText('Lagging Milestone Target')).toBeInTheDocument();
      expect(screen.getByText('AT RISK')).toBeInTheDocument();
      expect(screen.getByText('Review overdue tasks')).toBeInTheDocument();
      expect(screen.getByText('USD Portfolio Insights')).toBeInTheDocument();
    });
  });
});
