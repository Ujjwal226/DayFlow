import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';
import { Eye, EyeOff, Loader2, AlertCircle } from 'lucide-react';

export const LoginForm: React.FC = () => {
  const { login, resendVerification } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isUnverifiedError, setIsUnverifiedError] = useState(false);
  const [resendStatus, setResendStatus] = useState<string | null>(null);
  const [isResending, setIsResending] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Check if we were redirected from registration with success message
  const successMessage = (location.state as { message?: string })?.message;
  const fromLocation = (location.state as { from?: { pathname: string } })?.from?.pathname || '/dashboard';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsUnverifiedError(false);
    setResendStatus(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setError('Email address is required.');
      return;
    }
    if (!password) {
      setError('Password is required.');
      return;
    }

    setIsSubmitting(true);
    try {
      await login({
        email: trimmedEmail,
        password,
      });
      navigate(fromLocation, { replace: true });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Invalid email or password.';
      const lower = msg.toLowerCase();
      if (lower.includes('not verified') || lower.includes('verify your email')) {
        setIsUnverifiedError(true);
        setError(
          "Your email address hasn't been verified yet. Please check your inbox and click the verification link before signing in. If you can't find the email, check your Spam or Junk folder."
        );
      } else {
        setError(msg);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResendVerification = async () => {
    const trimmedEmail = email.trim();
    if (!trimmedEmail) return;
    setIsResending(true);
    setResendStatus(null);
    try {
      await resendVerification(trimmedEmail);
      setResendStatus('Verification email sent. Please check your inbox and Spam or Junk folder.');
    } catch (err: unknown) {
      setResendStatus(err instanceof Error ? err.message : 'Unable to resend verification email.');
    } finally {
      setIsResending(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-5" noValidate>
      {successMessage && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-sm">
          {successMessage}
        </div>
      )}

      {error && (
        <div
          className={`p-3.5 rounded-xl border text-sm space-y-2 ${
            isUnverifiedError
              ? 'bg-amber-500/10 border-amber-500/20 text-amber-300'
              : 'bg-rose-500/10 border-rose-500/20 text-rose-300'
          }`}
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className={`w-5 h-5 shrink-0 mt-0.5 ${isUnverifiedError ? 'text-amber-400' : 'text-rose-400'}`} />
            <span>{error}</span>
          </div>
          {isUnverifiedError && (
            <div className="pl-7 space-y-1.5">
              <button
                type="button"
                onClick={handleResendVerification}
                disabled={isResending}
                className="text-xs font-medium text-emerald-400 hover:text-emerald-300 underline disabled:opacity-50"
              >
                {isResending ? 'Sending verification email...' : 'Resend verification email'}
              </button>
              {resendStatus && <p className="text-xs text-slate-300">{resendStatus}</p>}
            </div>
          )}
        </div>
      )}

      <div>
        <label htmlFor="email" className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
          Email address
        </label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
          className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700/80 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50 focus:border-emerald-500 transition text-sm"
        />
      </div>

      <div>
        <div className="flex items-center justify-between mb-1.5">
          <label htmlFor="password" className="block text-xs font-semibold uppercase tracking-wider text-slate-300">
            Password
          </label>
          <Link
            to="/forgot-password"
            className="text-xs text-emerald-400 hover:text-emerald-300 transition"
          >
            Forgot password?
          </Link>
        </div>
        <div className="relative">
          <input
            id="password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="w-full px-3.5 py-2.5 pr-10 rounded-xl bg-slate-950 border border-slate-700/80 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50 focus:border-emerald-500 transition text-sm"
          />
          <button
            type="button"
            onClick={() => setShowPassword(!showPassword)}
            aria-label={showPassword ? 'Hide password' : 'Show password'}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 transition"
          >
            {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        </div>
      </div>

      <button
        type="submit"
        disabled={isSubmitting}
        className="w-full py-2.5 px-4 rounded-xl bg-emerald-500 hover:bg-emerald-600 disabled:opacity-50 text-white font-medium text-sm shadow-lg shadow-emerald-500/20 transition flex items-center justify-center gap-2"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Signing in...</span>
          </>
        ) : (
          <span>Sign In</span>
        )}
      </button>

      <div className="text-center text-xs text-slate-400 pt-2 border-t border-slate-800">
        Don&apos;t have an account?{' '}
        <Link to="/register" className="text-emerald-400 hover:text-emerald-300 font-medium transition">
          Create account
        </Link>
      </div>
    </form>
  );
};

