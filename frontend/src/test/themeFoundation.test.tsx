import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { ThemeProvider } from '../context/ThemeContext';
import { ThemeSwitcher, Button, Input, Card, Badge, EmptyState, Skeleton } from '../components/ui';

function mockMatchMedia(prefersDark: boolean) {
  const listeners: ((e: MediaQueryListEvent) => void)[] = [];
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: prefersDark,
      media: query,
      onchange: null,
      addEventListener: (_: string, cb: (e: MediaQueryListEvent) => void) => listeners.push(cb),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
  return {
    triggerChange: (nextDark: boolean) => {
      listeners.forEach((cb) => cb({ matches: nextDark } as MediaQueryListEvent));
    },
  };
}

describe('Theme Foundation & UI Primitives', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove('light', 'dark');
    mockMatchMedia(false);
  });

  it('switches between light, dark, and system themes and persists to localStorage', () => {
    render(
      <ThemeProvider>
        <ThemeSwitcher />
      </ThemeProvider>
    );

    expect(document.documentElement.classList.contains('light')).toBe(true);

    fireEvent.click(screen.getByRole('button', { name: /switch to dark theme/i }));
    expect(document.documentElement.classList.contains('dark')).toBe(true);
    expect(localStorage.getItem('dayflow-theme')).toBe('dark');

    fireEvent.click(screen.getByRole('button', { name: /switch to light theme/i }));
    expect(document.documentElement.classList.contains('light')).toBe(true);
    expect(localStorage.getItem('dayflow-theme')).toBe('light');

    fireEvent.click(screen.getByRole('button', { name: /switch to system theme/i }));
    expect(localStorage.getItem('dayflow-theme')).toBe('system');
  });

  it('responds to system theme changes when System is selected', () => {
    const mm = mockMatchMedia(false);
    render(
      <ThemeProvider>
        <ThemeSwitcher />
      </ThemeProvider>
    );

    expect(document.documentElement.classList.contains('light')).toBe(true);
    act(() => {
      mm.triggerChange(true);
    });
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  it('renders foundational UI components with accessible labels and states', () => {
    render(
      <Card>
        <Input label="Workspace Name" placeholder="Enter name" error="Required" />
        <Badge variant="primary">Beta</Badge>
        <Button isLoading>Saving</Button>
        <Skeleton className="h-4 w-24" />
        <EmptyState title="No items" description="Create your first item." />
      </Card>
    );

    expect(screen.getByLabelText('Workspace Name')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent('Required');
    expect(screen.getByRole('button', { name: /saving/i })).toBeDisabled();
    expect(screen.getByText('Beta')).toBeInTheDocument();
    expect(screen.getByText('No items')).toBeInTheDocument();
  });
});
