import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { dashboardApi } from '../api/dashboard';
import { DashboardWidgetConfig } from '../types/dashboard';
import { DashboardGrid } from '../components/dashboard/DashboardGrid';
import { DashboardCustomizerModal } from '../components/dashboard/DashboardCustomizerModal';
import { Sliders, RefreshCw, AlertCircle, Plus } from 'lucide-react';

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();

  const [widgets, setWidgets] = useState<DashboardWidgetConfig[]>([]);
  const [layoutLoading, setLayoutLoading] = useState<boolean>(true);
  const [layoutError, setLayoutError] = useState<string | null>(null);

  const [isCustomizerOpen, setIsCustomizerOpen] = useState<boolean>(false);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const customizeBtnRef = React.useRef<HTMLButtonElement>(null);

  const fetchLayout = async () => {
    setLayoutLoading(true);
    setLayoutError(null);
    try {
      const data = await dashboardApi.getLayout();
      setWidgets(data.widgets);
    } catch {
      setLayoutError('Failed to load your dashboard configuration.');
    } finally {
      setLayoutLoading(false);
    }
  };

  useEffect(() => {
    fetchLayout();
  }, []);

  const handleCloseCustomizer = () => {
    setIsCustomizerOpen(false);
    setSaveError(null);
    setTimeout(() => {
      customizeBtnRef.current?.focus();
    }, 50);
  };

  const handleSaveLayout = async (updatedWidgets: DashboardWidgetConfig[]) => {
    setIsSaving(true);
    setSaveError(null);
    try {
      const saved = await dashboardApi.updateLayout(updatedWidgets);
      setWidgets(saved.widgets);
      setIsCustomizerOpen(false);
      setTimeout(() => {
        customizeBtnRef.current?.focus();
      }, 50);
    } catch {
      setSaveError('Failed to save layout changes. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleResetLayout = async () => {
    setIsSaving(true);
    setSaveError(null);
    try {
      const defaultLayout = await dashboardApi.resetLayout();
      setWidgets(defaultLayout.widgets);
      setIsCustomizerOpen(false);
      setTimeout(() => {
        customizeBtnRef.current?.focus();
      }, 50);
    } catch {
      setSaveError('Failed to reset layout to defaults.');
    } finally {
      setIsSaving(false);
    }
  };

  const todayLabel = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  });

  return (
    <div className="space-y-6">
      {/* Welcome Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="text-xs font-medium text-primary uppercase tracking-wider">{todayLabel}</p>
          <h2 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight mt-0.5">
            {user?.display_name ? `Welcome back, ${user.display_name}` : 'Personal Workspace'}
          </h2>
          <p className="text-muted-foreground text-xs sm:text-sm mt-1">
            Your customized productivity dashboard and actionable overview.
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <Link
            to="/tasks"
            className="px-3.5 py-2 rounded-lg bg-primary hover:bg-primary-hover text-primary-foreground text-xs font-medium transition-colors inline-flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            <span>Quick Add Task</span>
          </Link>

          <button
            ref={customizeBtnRef}
            onClick={() => setIsCustomizerOpen(true)}
            className="px-3.5 py-2 rounded-lg bg-card hover:bg-muted text-foreground border border-border text-xs font-medium transition-colors inline-flex items-center gap-2 shadow-sm"
          >
            <Sliders className="w-4 h-4 text-primary" />
            <span>Customize Dashboard</span>
          </button>
        </div>
      </div>

      {/* Dashboard Grid / Loading / Error State */}
      {layoutLoading ? (
        <div className="flex flex-col items-center justify-center py-20 text-muted-foreground space-y-3">
          <RefreshCw className="w-7 h-7 animate-spin text-primary" />
          <p className="text-sm font-medium">Loading your dashboard layout...</p>
        </div>
      ) : layoutError ? (
        <div className="flex flex-col items-center justify-center py-16 text-center max-w-md mx-auto">
          <div className="w-12 h-12 rounded-xl bg-danger/10 border border-danger/20 flex items-center justify-center text-danger mb-4">
            <AlertCircle className="w-6 h-6" />
          </div>
          <h3 className="text-base font-bold text-foreground mb-1">Layout Unavailable</h3>
          <p className="text-xs text-muted-foreground mb-4">{layoutError}</p>
          <button
            onClick={fetchLayout}
            className="px-4 py-2 rounded-lg bg-primary hover:bg-primary-hover text-primary-foreground text-xs font-semibold transition-colors inline-flex items-center gap-2 shadow-sm"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Retry Loading</span>
          </button>
        </div>
      ) : (
        <DashboardGrid widgets={widgets} />
      )}

      {/* Customizer Modal */}
      <DashboardCustomizerModal
        isOpen={isCustomizerOpen}
        onClose={handleCloseCustomizer}
        currentWidgets={widgets}
        onSave={handleSaveLayout}
        onReset={handleResetLayout}
        isSaving={isSaving}
        saveError={saveError}
      />
    </div>
  );
};
