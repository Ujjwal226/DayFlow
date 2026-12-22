import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { TaskDetailsPage } from '../pages/TaskDetailsPage';
import { tasksApi } from '../api/tasks';
import { categoriesApi } from '../api/categories';
import { tagsApi } from '../api/tags';
import { activityLogsApi } from '../api/activityLogs';
import { apiClient } from '../api/client';

vi.mock('../api/tasks');
vi.mock('../api/categories');
vi.mock('../api/tags');
vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client');
  return {
    ...actual,
    apiClient: {
      ...actual.apiClient,
      get: vi.fn(),
    },
  };
});

describe('TaskDetailsPage Regression Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders task details without crashing when tags/subtasks are empty and activity API uses /api/v1 prefix', async () => {
    const taskId = 'd0e98c61-c26e-490a-8d40-71f5dfd9877a';

    vi.mocked(tasksApi.getTask).mockResolvedValueOnce({
      id: taskId,
      user_id: 'user-1',
      title: 'DayFlow QA - Complete my first task',
      description: 'Testing Task',
      status: 'TODO',
      priority: 'HIGH',
      due_date: '2026-12-10T10:00:00Z',
      start_date: null,
      completed_at: null,
      is_archived: false,
      category_id: null,
      project_id: null,
      parent_task_id: null,
      recurring_task_id: null,
      is_overdue: false,
      category: null,
      tags: [],
      subtasks: [],
      progress: {
        total_subtasks: 0,
        completed_subtasks: 0,
        remaining_subtasks: 0,
        progress_percentage: 0,
      },
      created_at: '2026-12-01T10:00:00Z',
      updated_at: '2026-12-01T10:00:00Z',
    });

    vi.mocked(categoriesApi.listCategories).mockResolvedValueOnce([]);
    vi.mocked(tagsApi.listTags).mockResolvedValueOnce([]);
    vi.mocked(apiClient.get).mockResolvedValueOnce({
      data: {
        items: [],
        total: 0,
        page: 1,
        page_size: 10,
        total_pages: 0,
      },
    });

    render(
      <MemoryRouter initialEntries={[`/tasks/${taskId}`]}>
        <Routes>
          <Route path="/tasks/:taskId" element={<TaskDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DayFlow QA - Complete my first task')).toBeInTheDocument();
    });

    expect(screen.getByText('Testing Task')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('No activity recorded for this task yet.')).toBeInTheDocument();
    });
    expect(apiClient.get).toHaveBeenCalledWith(`/api/v1/tasks/${taskId}/activity`, {
      params: { page: 1, page_size: 10 },
    });
  });

  it('handles malformed or non-JSON activity response without throwing undefined length error', async () => {
    const taskId = 'd0e98c61-c26e-490a-8d40-71f5dfd9877a';

    vi.mocked(tasksApi.getTask).mockResolvedValueOnce({
      id: taskId,
      user_id: 'user-1',
      title: 'DayFlow QA - Complete my first task',
      description: 'Testing Task',
      status: 'TODO',
      priority: 'HIGH',
      due_date: '2026-12-10T10:00:00Z',
      start_date: null,
      completed_at: null,
      is_archived: false,
      category_id: null,
      project_id: null,
      parent_task_id: null,
      recurring_task_id: null,
      is_overdue: false,
      category: null,
      tags: [],
      subtasks: [],
      progress: {
        total_subtasks: 0,
        completed_subtasks: 0,
        remaining_subtasks: 0,
        progress_percentage: 0,
      },
      created_at: '2026-12-01T10:00:00Z',
      updated_at: '2026-12-01T10:00:00Z',
    });

    vi.mocked(categoriesApi.listCategories).mockResolvedValueOnce([]);
    vi.mocked(tagsApi.listTags).mockResolvedValueOnce([]);
    vi.spyOn(activityLogsApi, 'getTaskActivityTimeline').mockResolvedValueOnce(
      '<!doctype html><html></html>' as unknown as Awaited<
        ReturnType<typeof activityLogsApi.getTaskActivityTimeline>
      >
    );

    render(
      <MemoryRouter initialEntries={[`/tasks/${taskId}`]}>
        <Routes>
          <Route path="/tasks/:taskId" element={<TaskDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DayFlow QA - Complete my first task')).toBeInTheDocument();
    });

    await waitFor(() => {
      expect(screen.getByText('No activity recorded for this task yet.')).toBeInTheDocument();
    });
  });
});
