import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ThemeProvider } from '../context/ThemeContext';
import { WelcomePage } from '../pages/WelcomePage';

describe('WelcomePage', () => {
  it('renders DayFlow branding, navigation links, and no System Health panel', () => {
    render(
      <ThemeProvider>
        <MemoryRouter>
          <WelcomePage />
        </MemoryRouter>
      </ThemeProvider>
    );

    expect(screen.getByRole('heading', { name: 'DayFlow' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Sign In' })).toHaveAttribute('href', '/login');
    expect(screen.getByRole('link', { name: 'Get Started' })).toHaveAttribute('href', '/register');
    expect(screen.getByText('Manage tasks')).toBeInTheDocument();

    expect(screen.queryByText(/System Health & Connectivity/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Backend Core/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/API Liveness/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/PostgreSQL 18/i)).not.toBeInTheDocument();
  });
});
