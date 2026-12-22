import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { CalendarPage } from '../pages/CalendarPage';
import { calendarApi } from '../api/calendar';

vi.mock('../api/calendar');
vi.mock('../hooks/useAuth', () => ({
  useAuth: () => ({
    logout: vi.fn(),
    logoutAll: vi.fn(),
    isLoading: false,
  }),
}));

describe('CalendarPage Regression Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders calendar views safely when feed returns empty items', async () => {
    vi.mocked(calendarApi.getFeed).mockResolvedValueOnce({
      items: [],
      range_start: '2026-12-01T00:00:00Z',
      range_end: '2027-01-11T00:00:00Z',
      timezone: 'UTC',
      total: 0,
    });

    render(
      <MemoryRouter>
        <CalendarPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(calendarApi.getFeed).toHaveBeenCalledTimes(1);
    });

    expect(screen.getByText('Month')).toBeInTheDocument();
  });

  it('handles malformed or non-JSON feed response without throwing undefined filter error', async () => {
    vi.mocked(calendarApi.getFeed).mockResolvedValueOnce(
      '<!doctype html><html></html>' as unknown as Awaited<ReturnType<typeof calendarApi.getFeed>>
    );

    render(
      <MemoryRouter>
        <CalendarPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(calendarApi.getFeed).toHaveBeenCalledTimes(1);
    });

    expect(screen.getByText('Month')).toBeInTheDocument();
  });
});
