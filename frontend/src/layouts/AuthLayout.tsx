import React from 'react';
import { Link } from 'react-router-dom';
import { ThemeSwitcher } from '../components/ui/ThemeSwitcher';

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}

export const AuthLayout: React.FC<AuthLayoutProps> = ({ title, subtitle, children }) => {
  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col justify-between py-8 sm:px-6 lg:px-8 relative overflow-hidden">
      {/* Subtle purple ambient background */}
      <div className="absolute top-[-12%] left-[-10%] w-[36rem] h-[36rem] bg-primary/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-[-12%] right-[-10%] w-[32rem] h-[32rem] bg-brand-400/10 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-md w-full mx-auto px-4 sm:px-0 flex justify-end z-10">
        <ThemeSwitcher />
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-md z-10 px-4 sm:px-0 my-auto py-6">
        <Link to="/" className="flex items-center justify-center gap-3 group mb-6">
          <div className="w-10 h-10 rounded-xl bg-primary text-primary-foreground flex items-center justify-center font-bold shadow-sm group-hover:scale-105 transition-transform">
            DF
          </div>
          <span className="font-bold text-2xl tracking-tight text-foreground group-hover:text-primary transition-colors">
            DayFlow
          </span>
        </Link>

        <h2 className="text-center text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
          {title}
        </h2>
        <p className="mt-2 text-center text-sm text-muted-foreground">{subtitle}</p>

        <div className="mt-7 bg-card text-card-foreground border border-border rounded-xl p-6 sm:p-8 shadow-sm">
          {children}
        </div>
      </div>

      <footer className="text-center text-xs text-muted-foreground z-10">
        DayFlow &copy; 2026 &bull; Secure Multi-User Productivity &amp; Finance
      </footer>
    </div>
  );
};
