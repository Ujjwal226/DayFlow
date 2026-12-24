import React, { useState, useEffect, useCallback } from 'react';
import { Settings, RefreshCw, History } from 'lucide-react';
import { focusApi } from '../api/focus';
import { tasksApi } from '../api/tasks';
import {
  FocusSessionActiveResponse,
  FocusPreference,
  FocusAnalyticsOverview,
  FocusSession,
  FocusSessionType,
  FocusPreferenceUpdatePayload,
} from '../types/focus';
import { Task } from '../types/task';
import { PomodoroTimer } from '../components/focus/PomodoroTimer';
import { FocusAnalyticsCard } from '../components/focus/FocusAnalyticsCard';
import { FocusPreferencesModal } from '../components/focus/FocusPreferencesModal';

export const FocusPage: React.FC = () => {
  const [activeSession, setActiveSession] = useState<FocusSessionActiveResponse | null>(null);
  const [preferences, setPreferences] = useState<FocusPreference | null>(null);
  const [analytics, setAnalytics] = useState<FocusAnalyticsOverview | null>(null);
  const [history, setHistory] = useState<FocusSession[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);
      const [activeRes, prefRes, anRes, histRes, taskRes] = await Promise.all([
        focusApi.getActiveSession(),
        focusApi.getPreferences(),
        focusApi.getAnalytics(),
        focusApi.getSessionHistory(15),
        tasksApi.listTasks({ page_size: 100 }),
      ]);

      setActiveSession(activeRes);
      setPreferences(prefRes);
      setAnalytics(anRes);
      setHistory(histRes);
      setTasks(taskRes.items);

      if (activeRes?.task_id) {
        setSelectedTaskId(activeRes.task_id);
      }
    } catch (err: unknown) {
      console.error('Failed to load focus state:', err);
      setError('Failed to load focus data. Please try again.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleStart = async (type: FocusSessionType, plannedSeconds: number, taskId?: string | null) => {
    try {
      setIsLoading(true);
      setError(null);
      const session = await focusApi.startSession({
        session_type: type,
        planned_duration_seconds: plannedSeconds,
        task_id: taskId,
      });
      setActiveSession(session);
      // Reload analytics & history
      const [anRes, histRes] = await Promise.all([
        focusApi.getAnalytics(),
        focusApi.getSessionHistory(15),
      ]);
      setAnalytics(anRes);
      setHistory(histRes);
    } catch (err: unknown) {
      console.error('Error starting session:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to start session');
    } finally {
      setIsLoading(false);
    }
  };

  const handlePause = async () => {
    if (!activeSession) return;
    try {
      setIsLoading(true);
      setError(null);
      const updated = await focusApi.pauseSession(activeSession.id);
      setActiveSession(updated);
    } catch (err: unknown) {
      console.error('Error pausing session:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to pause session');
    } finally {
      setIsLoading(false);
    }
  };

  const handleResume = async () => {
    if (!activeSession) return;
    try {
      setIsLoading(true);
      setError(null);
      const updated = await focusApi.resumeSession(activeSession.id);
      setActiveSession(updated);
    } catch (err: unknown) {
      console.error('Error resuming session:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to resume session');
    } finally {
      setIsLoading(false);
    }
  };

  const handleComplete = async () => {
    if (!activeSession) return;
    try {
      setIsLoading(true);
      setError(null);
      await focusApi.completeSession(activeSession.id);
      setActiveSession(null);
      // Refresh analytics and history
      const [anRes, histRes] = await Promise.all([
        focusApi.getAnalytics(),
        focusApi.getSessionHistory(15),
      ]);
      setAnalytics(anRes);
      setHistory(histRes);
    } catch (err: unknown) {
      console.error('Error completing session:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to complete session');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAbandon = async () => {
    if (!activeSession) return;
    try {
      setIsLoading(true);
      setError(null);
      await focusApi.abandonSession(activeSession.id);
      setActiveSession(null);
      // Refresh analytics and history
      const [anRes, histRes] = await Promise.all([
        focusApi.getAnalytics(),
        focusApi.getSessionHistory(15),
      ]);
      setAnalytics(anRes);
      setHistory(histRes);
    } catch (err: unknown) {
      console.error('Error abandoning session:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to abandon session');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSkip = async () => {
    if (!activeSession) return;
    try {
      setIsLoading(true);
      setError(null);
      const transitioned = await focusApi.skipSession(activeSession.id);
      setActiveSession(transitioned);
      // Refresh analytics and history
      const [anRes, histRes] = await Promise.all([
        focusApi.getAnalytics(),
        focusApi.getSessionHistory(15),
      ]);
      setAnalytics(anRes);
      setHistory(histRes);
    } catch (err: unknown) {
      console.error('Error skipping session:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to skip session');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSavePreferences = async (payload: FocusPreferenceUpdatePayload) => {
    try {
      const updated = await focusApi.updatePreferences(payload);
      setPreferences(updated);
      const anRes = await focusApi.getAnalytics();
      setAnalytics(anRes);
    } catch (err: unknown) {
      console.error('Error updating preferences:', err);
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || 'Failed to update preferences');
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-8">
      {/* Header bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            Focus & Pomodoro
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Deep work timer with task linking and daily streak goals.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => loadData()}
            disabled={isLoading}
            className="p-2 text-muted-foreground hover:text-foreground rounded-lg hover:bg-muted transition-colors"
            title="Refresh"
          >
            <RefreshCw className={`w-5 h-5 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={() => setIsSettingsOpen(true)}
            className="flex items-center gap-2 px-4 py-2 bg-card hover:bg-muted border border-border text-foreground rounded-xl font-medium text-xs transition-colors"
          >
            <Settings className="w-4 h-4" />
            <span>Settings</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-destructive/10 border border-destructive/20 rounded-xl text-destructive text-sm">
          {error}
        </div>
      )}

      {/* Main Grid: Timer on Left, Analytics on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-6">
          <PomodoroTimer
            activeSession={activeSession}
            preferences={preferences}
            tasks={tasks}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
            onStart={handleStart}
            onPause={handlePause}
            onResume={handleResume}
            onComplete={handleComplete}
            onAbandon={handleAbandon}
            onSkip={handleSkip}
            isLoading={isLoading}
          />
        </div>

        <div className="lg:col-span-6 space-y-6">
          <FocusAnalyticsCard analytics={analytics} />
        </div>
      </div>

      {/* Recent Session History */}
      <div className="bg-card rounded-2xl shadow-sm border border-border p-6">
        <h3 className="text-md font-bold text-foreground flex items-center gap-2 mb-4">
          <History className="w-5 h-5 text-primary" />
          Recent Sessions
        </h3>

        {history.length === 0 ? (
          <div className="py-8 text-center text-sm text-muted-foreground">
            No focus sessions recorded yet. Start a session to build your deep work streak!
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-muted-foreground font-semibold uppercase">
                  <th className="py-2.5 px-3">Date</th>
                  <th className="py-2.5 px-3">Type</th>
                  <th className="py-2.5 px-3">Linked Task</th>
                  <th className="py-2.5 px-3">Duration</th>
                  <th className="py-2.5 px-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border font-medium">
                {history.map((s) => {
                  const mins = Math.round(s.actual_duration_seconds / 60);
                  return (
                    <tr key={s.id} className="hover:bg-muted/50 transition-colors">
                      <td className="py-3 px-3 text-muted-foreground">
                        {new Date(s.started_at).toLocaleString([], {
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                            s.session_type === 'FOCUS'
                              ? 'bg-primary/15 text-primary'
                              : 'bg-success/15 text-success'
                          }`}
                        >
                          {s.session_type.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="py-3 px-3 text-foreground max-w-[200px] truncate">
                        {s.task_title || '-'}
                      </td>
                      <td className="py-3 px-3 text-muted-foreground">
                        {mins} min
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-extrabold ${
                            s.status === 'COMPLETED'
                              ? 'text-success bg-success/15'
                              : s.status === 'ABANDONED'
                              ? 'text-destructive bg-destructive/15'
                              : 'text-warning bg-warning/15'
                          }`}
                        >
                          {s.status}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <FocusPreferencesModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        preferences={preferences}
        onSave={handleSavePreferences}
      />
    </div>
  );
};
