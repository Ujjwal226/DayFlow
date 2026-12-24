import React from 'react';
import { Link } from 'react-router-dom';
import { useHealthCheck } from '../hooks/useHealthCheck';
import { ThemeSwitcher } from '../components/ui/ThemeSwitcher';
import {
  Activity,
  Database,
  Server,
  RefreshCw,
  CheckCircle2,
  XCircle,
  Clock,
  Layers,
  ArrowUpRight,
  CheckSquare,
  FolderKanban,
  Wallet,
  Repeat,
  BarChart3,
} from 'lucide-react';

export const WelcomePage: React.FC = () => {
  const { root, liveness, readiness, isLoading, error, lastChecked, refetch } =
    useHealthCheck(15000);

  const isBackendHealthy = liveness?.status === 'ok';
  const isDbHealthy = readiness?.database === 'connected';

  // Derive dynamic API documentation URL safely:
  // - In production (PROD): never fallback to localhost; only show if VITE_API_BASE_URL and root.documentation are both set.
  // - In development (DEV): permit localhost:8000 fallback if VITE_API_BASE_URL is unset.
  const isDev = import.meta.env.DEV;
  const configuredApiUrl = (import.meta.env.VITE_API_BASE_URL || (isDev ? 'http://localhost:8000' : '')).replace(/\/+$/, '');
  const docsPath = root?.documentation;
  const docsUrl = docsPath && configuredApiUrl ? (docsPath.startsWith('http') ? docsPath : `${configuredApiUrl}${docsPath}`) : null;

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col justify-between">
      {/* Top Navigation */}
      <header className="border-b border-border bg-card/90 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-xl bg-primary text-primary-foreground flex items-center justify-center font-bold shadow-sm">
              DF
            </div>
            <span className="font-semibold text-lg tracking-tight text-foreground">
              DayFlow
            </span>
          </div>

          <div className="flex items-center space-x-2 sm:space-x-3">
            <div className="flex items-center">
              <ThemeSwitcher />
            </div>
            <Link
              to="/login"
              className="px-3.5 py-1.5 rounded-lg text-xs font-medium text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="px-3.5 py-1.5 rounded-lg text-xs font-medium bg-primary hover:bg-primary-hover text-primary-foreground shadow-sm transition-colors"
            >
              Get Started
            </Link>
            <button
              onClick={() => refetch()}
              disabled={isLoading}
              className="p-1.5 rounded-lg bg-muted hover:bg-muted/80 text-muted-foreground hover:text-foreground border border-border transition-colors flex items-center gap-1.5 text-xs font-medium disabled:opacity-50"
              title="Refresh Health Status"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`}
              />
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-12 flex-1 flex flex-col justify-center w-full">
        <div className="text-center max-w-3xl mx-auto mb-12">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-accent text-accent-foreground text-xs font-medium mb-5">
            <span className="w-2 h-2 rounded-full bg-primary animate-pulse"></span>
            Personal Productivity &amp; Finance Platform
          </div>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-foreground mb-5">
            DayFlow
          </h1>
          <p className="text-base sm:text-lg text-muted-foreground leading-relaxed max-w-2xl mx-auto">
            Manage tasks, organise projects, track finances, build better routines, and understand your productivity in one unified workspace.
          </p>
        </div>

        {/* Value Highlights */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 max-w-5xl mx-auto w-full mb-10">
          {[
            { icon: CheckSquare, title: 'Manage tasks', desc: 'Priorities, subtasks & recurring schedules' },
            { icon: FolderKanban, title: 'Organise projects', desc: 'Kanban boards, goals & milestones' },
            { icon: Wallet, title: 'Track finances', desc: 'Accounts, budgets, transfers & savings' },
            { icon: Repeat, title: 'Build routines', desc: 'Focus timer, reminders & automations' },
            { icon: BarChart3, title: 'Understand output', desc: 'Productivity & financial analytics' },
          ].map(({ icon: Icon, title, desc }) => (
            <div key={title} className="bg-card border border-border rounded-xl p-4 text-left shadow-sm">
              <div className="w-8 h-8 rounded-lg bg-accent text-accent-foreground flex items-center justify-center mb-2.5">
                <Icon className="w-4 h-4" />
              </div>
              <h2 className="text-xs font-semibold text-foreground">{title}</h2>
              <p className="text-[11px] text-muted-foreground mt-1">{desc}</p>
            </div>
          ))}
        </div>

        {/* System Health Status Panel */}
        <div className="max-w-3xl mx-auto w-full bg-card border border-border rounded-xl p-6 sm:p-8 shadow-sm">
          <div className="flex items-center justify-between pb-6 border-b border-slate-700/60 mb-6">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-slate-700/50 text-emerald-400">
                <Activity className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-white">
                  System Health & Connectivity
                </h2>
                <p className="text-xs text-slate-400">
                  Live verification of backend services and PostgreSQL database
                </p>
              </div>
            </div>

            {lastChecked && (
              <div className="flex items-center gap-1.5 text-xs text-slate-400 font-mono">
                <Clock className="w-3.5 h-3.5" />
                <span>{lastChecked.toLocaleTimeString()}</span>
              </div>
            )}
          </div>

          {/* Error Banner */}
          {error && (
            <div className="mb-6 p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 flex items-start gap-3">
              <XCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              <div className="text-sm">
                <div className="font-semibold text-rose-300">Backend Connection Error</div>
                <div className="text-rose-400/90 text-xs mt-1">{error}</div>
              </div>
            </div>
          )}

          {/* Health Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {/* Backend API Root & Meta */}
            <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-700/50 flex flex-col justify-between">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                  <Server className="w-4 h-4 text-slate-400" />
                  <span>Backend Core</span>
                </div>
                {root ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                ) : (
                  <XCircle className="w-4 h-4 text-rose-400" />
                )}
              </div>
              <div>
                <div className="text-xl font-bold text-white">
                  {root ? root.app_name : 'DayFlow Core'}
                </div>
                <div className="text-xs text-slate-400 mt-1">
                  Version: <span className="font-mono text-slate-300">{root?.version || 'N/A'}</span>
                </div>
              </div>
            </div>

            {/* Application Liveness */}
            <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-700/50 flex flex-col justify-between">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                  <Activity className="w-4 h-4 text-slate-400" />
                  <span>API Liveness</span>
                </div>
                {isBackendHealthy ? (
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]"></span>
                ) : (
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-400 shadow-[0_0_8px_rgba(251,113,133,0.6)]"></span>
                )}
              </div>
              <div>
                <div className="text-xl font-bold capitalize text-white">
                  {liveness ? liveness.status : isLoading ? 'Checking...' : 'Offline'}
                </div>
                <div className="text-xs text-slate-400 mt-1">
                  Service:{' '}
                  <span className="font-mono text-slate-300">
                    {liveness?.service || 'backend'}
                  </span>
                </div>
              </div>
            </div>

            {/* Database Readiness */}
            <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-700/50 flex flex-col justify-between">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                  <Database className="w-4 h-4 text-slate-400" />
                  <span>PostgreSQL</span>
                </div>
                {isDbHealthy ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                ) : (
                  <XCircle className="w-4 h-4 text-amber-400" />
                )}
              </div>
              <div>
                <div className="text-xl font-bold capitalize text-white">
                  {readiness?.database || (isLoading ? 'Checking...' : 'Disconnected')}
                </div>
                <div className="text-xs text-slate-400 mt-1 truncate" title={readiness?.details || ''}>
                  {readiness?.details || 'Database connection status'}
                </div>
              </div>
            </div>
          </div>

          {/* Quick links & Documentation */}
          <div className="mt-6 pt-5 border-t border-slate-700/60 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-slate-400" />
              <span>FastAPI 0.115 • React 18 • TypeScript • Tailwind CSS • SQLAlchemy 2.0</span>
            </div>
            {docsUrl && (
              <a
                href={docsUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-emerald-400 hover:text-emerald-300 font-medium transition"
              >
                <span>Swagger API Docs</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-800 py-6 text-center text-xs text-slate-500">
        DayFlow &copy; 2026. Production-Ready Architecture & Foundation.
      </footer>
    </div>
  );
};

