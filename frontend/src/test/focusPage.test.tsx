import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { FocusPage } from '../pages/FocusPage';
import { focusApi } from '../api/focus';
import { tasksApi } from '../api/tasks';
import { FocusSession } from '../types/focus';

vi.mock('../api/focus');
vi.mock('../api/tasks');

const mockPrefs = {
  id: 'pref-1',
  user_id: 'user-1',
  focus_duration_minutes: 25,
  short_break_duration_minutes: 5,
  long_break_duration_minutes: 15,
  long_break_interval: 4,
  auto_start_breaks: false,
  auto_start_focus: false,
  sound_enabled: false,
  browser_notifications_enabled: false,
  daily_goal_minutes: 120,
  updated_at: '2026-12-01T00:00:00Z',
};

const mockAnalytics = {
  daily: {
    today_focus_seconds: 0,
    today_completed_sessions: 0,
    daily_goal_minutes: 120,
    goal_completion_percentage: 0,
    streak_days: 0,
  },
  weekly: {
    total_focus_minutes: 0,
    total_completed_sessions: 0,
    average_session_minutes: 0,
    days: [],
  },
  task_breakdown: [],
  project_breakdown: [],
};

const makeSession = (overrides: Partial<FocusSession> = {}): FocusSession => ({
  id: 'session-1',
  user_id: 'user-1',
  task_id: null,
  project_id: null,
  session_type: 'FOCUS',
  status: 'ACTIVE',
  planned_duration_seconds: 1500,
  actual_duration_seconds: 0,
  accumulated_pause_seconds: 0,
  started_at: new Date().toISOString(),
  paused_at: null,
  completed_at: null,
  notes: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  remaining_seconds: 1500,
  is_expired: false,
  task_title: null,
  project_name: null,
  ...overrides,
});

describe('FocusPage Regression Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(focusApi.getPreferences).mockResolvedValue(mockPrefs);
    vi.mocked(focusApi.getAnalytics).mockResolvedValue(mockAnalytics);
    vi.mocked(focusApi.getSessionHistory).mockResolvedValue([]);
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 0,
    });
  });

  it('renders idle timer safely for a new user with no active session or history', async () => {
    vi.mocked(focusApi.getActiveSession).mockResolvedValueOnce(null);

    render(
      <MemoryRouter>
        <FocusPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('25:00')).toBeInTheDocument();
    });
    expect(screen.getByText('Start Focus')).toBeInTheDocument();
  });

  it('renders active flat FocusSessionResponse without crashing on task_id or status', async () => {
    const active = makeSession({
      task_id: 'task-42',
      task_title: 'Deep Work Task',
      status: 'ACTIVE',
    });
    vi.mocked(focusApi.getActiveSession).mockResolvedValueOnce(active);

    render(
      <MemoryRouter>
        <FocusPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Deep Work Task')).toBeInTheDocument();
    });
    expect(screen.getByText('Pause')).toBeInTheDocument();
    expect(screen.getByText('Complete')).toBeInTheDocument();
    expect(screen.getByText('Abandon')).toBeInTheDocument();
  });

  it('supports start, pause, resume, and complete transitions with flat session responses', async () => {
    vi.mocked(focusApi.getActiveSession).mockResolvedValueOnce(null);
    vi.mocked(focusApi.startSession).mockResolvedValueOnce(makeSession({ status: 'ACTIVE' }));
    vi.mocked(focusApi.pauseSession).mockResolvedValueOnce(
      makeSession({ status: 'PAUSED', paused_at: new Date().toISOString() })
    );
    vi.mocked(focusApi.resumeSession).mockResolvedValueOnce(makeSession({ status: 'ACTIVE' }));
    vi.mocked(focusApi.completeSession).mockResolvedValueOnce(
      makeSession({ status: 'COMPLETED', completed_at: new Date().toISOString() })
    );

    render(
      <MemoryRouter>
        <FocusPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Start Focus')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Start Focus'));
    await waitFor(() => {
      expect(screen.getByText('Pause')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Pause'));
    await waitFor(() => {
      expect(screen.getByText('Resume')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Resume'));
    await waitFor(() => {
      expect(screen.getByText('Complete')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Complete'));
    await waitFor(() => {
      expect(focusApi.completeSession).toHaveBeenCalledWith('session-1');
    });
  });

  it('displays error banner when focus API fails', async () => {
    vi.mocked(focusApi.getActiveSession).mockRejectedValueOnce(new Error('Network error'));

    render(
      <MemoryRouter>
        <FocusPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Failed to load focus data. Please try again.')).toBeInTheDocument();
    });
  });
});
