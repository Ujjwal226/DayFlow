import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { LoginForm } from '../components/auth/LoginForm';
import { RegisterForm } from '../components/auth/RegisterForm';
import { AuthContext } from '../context/auth-context';
import { AuthContextType } from '../types/auth';

const mockAuthContext: AuthContextType = {
  user: null,
  accessToken: null,
  isLoading: false,
  isAuthenticated: false,
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
  logoutAll: vi.fn(),
  refreshSession: vi.fn(),
  resendVerification: vi.fn(),
};

describe('Authentication Components', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('LoginForm', () => {
    it('renders email and password inputs and submits with valid data', async () => {
      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <LoginForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      const emailInput = screen.getByLabelText(/email address/i);
      const passwordInput = screen.getByLabelText(/^password/i);
      const submitBtn = screen.getByRole('button', { name: /sign in/i });

      await userEvent.type(emailInput, 'test@example.com');
      await userEvent.type(passwordInput, 'ValidPassword123!');
      await userEvent.click(submitBtn);

      await waitFor(() => {
        expect(mockAuthContext.login).toHaveBeenCalledWith({
          email: 'test@example.com',
          password: 'ValidPassword123!',
        });
      });
    });

    it('toggles password visibility', async () => {
      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <LoginForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      const passwordInput = screen.getByLabelText(/^password/i);
      expect(passwordInput).toHaveAttribute('type', 'password');

      const toggleBtn = screen.getByLabelText(/show password/i);
      await userEvent.click(toggleBtn);

      expect(passwordInput).toHaveAttribute('type', 'text');
    });

    it('validates empty inputs on submit', async () => {
      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <LoginForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      const submitBtn = screen.getByRole('button', { name: /sign in/i });
      await userEvent.click(submitBtn);

      expect(await screen.findByText(/email address is required/i)).toBeInTheDocument();
      expect(mockAuthContext.login).not.toHaveBeenCalled();
    });
  });

  describe('RegisterForm', () => {
    it('validates password requirements and matching passwords', async () => {
      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <RegisterForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      const nameInput = screen.getByLabelText(/full name/i);
      const emailInput = screen.getByLabelText(/email address/i);
      const passwordInput = screen.getByLabelText(/^password/i);
      const confirmInput = screen.getByLabelText(/^confirm password/i);
      const submitBtn = screen.getByRole('button', { name: /create account/i });

      await userEvent.type(nameInput, 'Alex Morgan');
      await userEvent.type(emailInput, 'alex@example.com');
      await userEvent.type(passwordInput, 'weak');
      await userEvent.type(confirmInput, 'mismatch');
      await userEvent.click(submitBtn);

      expect(
        await screen.findByText(/password does not satisfy requirements/i)
      ).toBeInTheDocument();
      expect(mockAuthContext.register).not.toHaveBeenCalled();
    });

    it('submits registration when all fields are valid', async () => {
      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <RegisterForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      const nameInput = screen.getByLabelText(/full name/i);
      const emailInput = screen.getByLabelText(/email address/i);
      const passwordInput = screen.getByLabelText(/^password/i);
      const confirmInput = screen.getByLabelText(/^confirm password/i);
      const submitBtn = screen.getByRole('button', { name: /create account/i });

      await userEvent.type(nameInput, 'Alex Morgan');
      await userEvent.type(emailInput, 'alex@example.com');
      await userEvent.type(passwordInput, 'ValidPassword123!');
      await userEvent.type(confirmInput, 'ValidPassword123!');
      await userEvent.click(submitBtn);

      await waitFor(() => {
        expect(mockAuthContext.register).toHaveBeenCalledWith({
          display_name: 'Alex Morgan',
          email: 'alex@example.com',
          password: 'ValidPassword123!',
        });
      });
    });

    it('displays duplicate-account message with Sign In and Forgot Password links on 409', async () => {
      vi.mocked(mockAuthContext.register).mockRejectedValueOnce(
        new Error(
          "An account with this email address already exists. Please sign in instead. If you've forgotten your password, use Forgot Password."
        )
      );

      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <RegisterForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      await userEvent.type(screen.getByLabelText(/full name/i), 'Alex Morgan');
      await userEvent.type(screen.getByLabelText(/email address/i), 'alex@example.com');
      await userEvent.type(screen.getByLabelText(/^password/i), 'ValidPassword123!');
      await userEvent.type(screen.getByLabelText(/^confirm password/i), 'ValidPassword123!');
      await userEvent.click(screen.getByRole('button', { name: /create account/i }));

      expect(
        await screen.findByText(/an account with this email address already exists/i)
      ).toBeInTheDocument();
      expect(screen.getAllByRole('link', { name: /sign in/i })[0]).toHaveAttribute('href', '/login');
      expect(screen.getByRole('link', { name: /forgot password/i })).toHaveAttribute(
        'href',
        '/forgot-password'
      );
    });
  });

  describe('Verification UX', () => {
    it('displays verification and Spam/Junk guidance when redirected from registration', () => {
      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter
            initialEntries={[
              {
                pathname: '/login',
                state: {
                  message:
                    "Your account has been created successfully! Please check your inbox and verify your email address before signing in. If you don't see the email, please check your Spam or Junk folder.",
                },
              },
            ]}
          >
            <LoginForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      expect(
        screen.getByText(/please check your inbox and verify your email address before signing in/i)
      ).toBeInTheDocument();
      expect(screen.getByText(/spam or junk folder/i)).toBeInTheDocument();
    });

    it('displays unverified login warning and resend verification button', async () => {
      vi.mocked(mockAuthContext.login).mockRejectedValueOnce(
        new Error('Email address is not verified. Please verify your email before logging in.')
      );
      vi.mocked(mockAuthContext.resendVerification).mockResolvedValueOnce(
        'Verification email sent.'
      );

      render(
        <AuthContext.Provider value={mockAuthContext}>
          <MemoryRouter>
            <LoginForm />
          </MemoryRouter>
        </AuthContext.Provider>
      );

      await userEvent.type(screen.getByLabelText(/email address/i), 'unverified@example.com');
      await userEvent.type(screen.getByLabelText(/^password/i), 'ValidPassword123!');
      await userEvent.click(screen.getByRole('button', { name: /sign in/i }));

      expect(
        await screen.findByText(/your email address hasn't been verified yet/i)
      ).toBeInTheDocument();
      expect(screen.getByText(/spam or junk folder/i)).toBeInTheDocument();

      const resendBtn = screen.getByRole('button', { name: /resend verification email/i });
      await userEvent.click(resendBtn);

      await waitFor(() => {
        expect(mockAuthContext.resendVerification).toHaveBeenCalledWith('unverified@example.com');
      });
    });
  });
});

