import React from 'react';
import { Link } from 'react-router-dom';
import { ThemeSwitcher } from '../components/ui/ThemeSwitcher';
import {
  CheckSquare,
  FolderKanban,
  Wallet,
  Repeat,
  BarChart3,
} from 'lucide-react';

export const WelcomePage: React.FC = () => {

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
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-800 py-6 text-center text-xs text-slate-500">
        DayFlow &copy; 2026. Production-Ready Architecture & Foundation.
      </footer>
    </div>
  );
};

