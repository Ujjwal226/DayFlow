import React, { useState, useEffect } from 'react';
import { getNotificationPreferences, updateNotificationPreferences } from '../api/notifications';
import { NotificationPreference } from '../types/notification';
import { NotificationBell } from '../components/notifications/NotificationBell';

export const NotificationPreferencesPage: React.FC = () => {
  const [preferences, setPreferences] = useState<NotificationPreference | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [saving, setSaving] = useState<boolean>(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    const fetchPrefs = async () => {
      try {
        const data = await getNotificationPreferences();
        setPreferences(data);
      } catch {
        // Failed
      } finally {
        setLoading(false);
      }
    };
    fetchPrefs();
  }, []);

  const handleToggle = (field: keyof NotificationPreference) => {
    if (!preferences) return;
    setPreferences({
      ...preferences,
      [field]: !preferences[field],
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!preferences) return;
    setSaving(true);
    setSuccessMessage(null);
    try {
      const updated = await updateNotificationPreferences({
        in_app_enabled: preferences.in_app_enabled,
        email_enabled: preferences.email_enabled,
        task_reminders_enabled: preferences.task_reminders_enabled,
        due_date_reminders_enabled: preferences.due_date_reminders_enabled,
        overdue_reminders_enabled: preferences.overdue_reminders_enabled,
        preferred_timezone: preferences.preferred_timezone,
        quiet_hours_enabled: preferences.quiet_hours_enabled,
        quiet_hours_start: preferences.quiet_hours_start,
        quiet_hours_end: preferences.quiet_hours_end,
      });
      setPreferences(updated);
      setSuccessMessage('Notification preferences saved successfully.');
    } catch {
      // Failed
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="p-12 text-center text-muted-foreground text-sm">Loading preferences...</div>;
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6" data-testid="notification-preferences-page">
      <div className="flex items-center justify-between pb-6 border-b border-border">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight">Notification Settings</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Customize how and when you receive reminders and alerts
          </p>
        </div>
        <NotificationBell />
      </div>

      {successMessage && (
        <div className="p-4 text-sm text-success bg-success/10 border border-success/20 rounded-xl">
          {successMessage}
        </div>
      )}

      <form onSubmit={handleSave} className="bg-card border border-border rounded-2xl p-6 shadow-sm space-y-6">
        <div>
          <h2 className="text-base font-semibold text-foreground mb-4">Delivery Channels</h2>
          <div className="space-y-3">
            <label className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/50 cursor-pointer transition-colors">
              <div>
                <div className="font-medium text-sm text-foreground">In-App Notifications</div>
                <div className="text-xs text-muted-foreground">Receive alerts in the notification center and bell dropdown</div>
              </div>
              <input
                type="checkbox"
                checked={preferences?.in_app_enabled || false}
                onChange={() => handleToggle('in_app_enabled')}
                className="rounded text-primary focus:ring-primary w-4 h-4 accent-primary"
              />
            </label>

            <label className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/50 cursor-pointer transition-colors">
              <div>
                <div className="font-medium text-sm text-foreground">Email Notifications</div>
                <div className="text-xs text-muted-foreground">Receive email reminders for high-priority alerts</div>
              </div>
              <input
                type="checkbox"
                checked={preferences?.email_enabled || false}
                onChange={() => handleToggle('email_enabled')}
                className="rounded text-primary focus:ring-primary w-4 h-4 accent-primary"
              />
            </label>
          </div>
        </div>

        <div className="border-t border-border pt-6">
          <h2 className="text-base font-semibold text-foreground mb-4">Notification Types</h2>
          <div className="space-y-3">
            <label className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/50 cursor-pointer transition-colors">
              <div>
                <div className="font-medium text-sm text-foreground">Task Reminders</div>
                <div className="text-xs text-muted-foreground">Alerts linked directly to tasks and scheduled follow-ups</div>
              </div>
              <input
                type="checkbox"
                checked={preferences?.task_reminders_enabled || false}
                onChange={() => handleToggle('task_reminders_enabled')}
                className="rounded text-primary focus:ring-primary w-4 h-4 accent-primary"
              />
            </label>

            <label className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/50 cursor-pointer transition-colors">
              <div>
                <div className="font-medium text-sm text-foreground">Due Date Reminders</div>
                <div className="text-xs text-muted-foreground">Alerts when tasks approach their scheduled due date</div>
              </div>
              <input
                type="checkbox"
                checked={preferences?.due_date_reminders_enabled || false}
                onChange={() => handleToggle('due_date_reminders_enabled')}
                className="rounded text-primary focus:ring-primary w-4 h-4 accent-primary"
              />
            </label>

            <label className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/50 cursor-pointer transition-colors">
              <div>
                <div className="font-medium text-sm text-foreground">Overdue Reminders</div>
                <div className="text-xs text-muted-foreground">Daily digests of past-due tasks</div>
              </div>
              <input
                type="checkbox"
                checked={preferences?.overdue_reminders_enabled || false}
                onChange={() => handleToggle('overdue_reminders_enabled')}
                className="rounded text-primary focus:ring-primary w-4 h-4 accent-primary"
              />
            </label>
          </div>
        </div>

        <div className="border-t border-border pt-6">
          <h2 className="text-base font-semibold text-foreground mb-4">Quiet Hours & Timezone</h2>
          <div className="space-y-4">
            <label className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/50 cursor-pointer transition-colors">
              <div>
                <div className="font-medium text-sm text-foreground">Enable Quiet Hours</div>
                <div className="text-xs text-muted-foreground">Mute non-critical notifications during designated quiet hours</div>
              </div>
              <input
                type="checkbox"
                checked={preferences?.quiet_hours_enabled || false}
                onChange={() => handleToggle('quiet_hours_enabled')}
                className="rounded text-primary focus:ring-primary w-4 h-4 accent-primary"
              />
            </label>

            {preferences?.quiet_hours_enabled && (
              <div className="grid grid-cols-2 gap-4 pl-3">
                <div>
                  <label className="block text-xs font-semibold text-muted-foreground mb-1">Start Time</label>
                  <input
                    type="time"
                    value={preferences?.quiet_hours_start || '22:00'}
                    onChange={(e) => setPreferences({ ...preferences, quiet_hours_start: e.target.value })}
                    className="w-full px-3 py-2 bg-background border border-border rounded-lg text-sm text-foreground"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-muted-foreground mb-1">End Time</label>
                  <input
                    type="time"
                    value={preferences?.quiet_hours_end || '08:00'}
                    onChange={(e) => setPreferences({ ...preferences, quiet_hours_end: e.target.value })}
                    className="w-full px-3 py-2 bg-background border border-border rounded-lg text-sm text-foreground"
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="pt-4 flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="px-6 py-2.5 text-sm font-semibold text-primary-foreground bg-primary hover:bg-primary-hover rounded-xl shadow-sm disabled:opacity-50 transition-colors"
          >
            {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </div>
      </form>
    </div>
  );
};

