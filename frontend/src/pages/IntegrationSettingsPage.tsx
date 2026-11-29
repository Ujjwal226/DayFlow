import React, { useEffect, useState, useCallback } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Calendar,
  RefreshCw,
  Mail,
  CheckCircle2,
  AlertCircle,
  Unlink,
  Send,
  Sliders,
  Sparkles,
  ArrowLeft,
} from 'lucide-react';
import {
  integrationsApi,
  GoogleCalendarConnection,
  GoogleCalendarItem,
  GoogleCalendarConflict,
  EmailDeliveryRecord,
} from '../api/integrations';

export const IntegrationSettingsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [googleConn, setGoogleConn] = useState<GoogleCalendarConnection | null>(null);
  const [calendars, setCalendars] = useState<GoogleCalendarItem[]>([]);
  const [conflicts, setConflicts] = useState<GoogleCalendarConflict[]>([]);
  const [loadingGoogle, setLoadingGoogle] = useState<boolean>(true);
  const [syncingGoogle, setSyncingGoogle] = useState<boolean>(false);
  const [googleMsg, setGoogleMsg] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  // Email state
  const [emailDeliveries, setEmailDeliveries] = useState<EmailDeliveryRecord[]>([]);
  const [testEmailRecipient, setTestEmailRecipient] = useState<string>('');
  const [sendingTestEmail, setSendingTestEmail] = useState<boolean>(false);
  const [emailMsg, setEmailMsg] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  const fetchGoogleConnection = useCallback(async () => {
    setLoadingGoogle(true);
    try {
      const conn = await integrationsApi.getGoogleConnection();
      setGoogleConn(conn);
      if (conn) {
        const [calList, confList] = await Promise.all([
          integrationsApi.listGoogleCalendars(),
          integrationsApi.listGoogleConflicts('PENDING'),
        ]);
        setCalendars(calList || []);
        setConflicts(confList || []);
      }
    } catch {
      // not connected or error
    } finally {
      setLoadingGoogle(false);
    }
  }, []);

  const fetchEmailDeliveries = useCallback(async () => {
    try {
      const list = await integrationsApi.getEmailDeliveries(10);
      setEmailDeliveries(list);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    fetchGoogleConnection();
    fetchEmailDeliveries();
  }, [fetchGoogleConnection, fetchEmailDeliveries]);

  // Handle OAuth callback params if redirected here with code & state
  useEffect(() => {
    const code = searchParams.get('code');
    const state = searchParams.get('state');
    if (code && state) {
      (async () => {
        try {
          const conn = await integrationsApi.submitGoogleCallback(code, state);
          setGoogleConn(conn);
          setGoogleMsg({ text: 'Google Calendar successfully connected!', type: 'success' });
          const calList = await integrationsApi.listGoogleCalendars();
          setCalendars(calList);
        } catch {
          setGoogleMsg({ text: 'Failed to complete Google OAuth authentication.', type: 'error' });
        }
      })();
    }
  }, [searchParams]);

  const handleConnectGoogle = async () => {
    try {
      const auth = await integrationsApi.getGoogleAuthUrl();
      window.location.href = auth.auth_url;
    } catch {
      setGoogleMsg({ text: 'Failed to initiate Google authorization.', type: 'error' });
    }
  };

  const handleDisconnectGoogle = async () => {
    if (!window.confirm('Are you sure you want to disconnect Google Calendar integration?')) return;
    try {
      await integrationsApi.disconnectGoogleCalendar();
      setGoogleConn(null);
      setCalendars([]);
      setGoogleMsg({ text: 'Google Calendar disconnected.', type: 'success' });
    } catch {
      setGoogleMsg({ text: 'Failed to disconnect Google Calendar.', type: 'error' });
    }
  };

  const handleSelectCalendar = async (calId: string, name: string) => {
    try {
      const updated = await integrationsApi.selectGoogleCalendar(calId, name);
      setGoogleConn(updated);
      setGoogleMsg({ text: `Syncing with calendar: ${name}`, type: 'success' });
    } catch {
      setGoogleMsg({ text: 'Failed to select calendar.', type: 'error' });
    }
  };

  const handleSyncGoogle = async () => {
    setSyncingGoogle(true);
    setGoogleMsg(null);
    try {
      const result = await integrationsApi.syncGoogleCalendar();
      if (result.status === 'SUCCESS') {
        setGoogleMsg({
          text: `Sync completed: ${result.synced_events_count} event(s) synced (${result.pushed_to_google} uploaded, ${result.pulled_from_google} imported).`,
          type: 'success',
        });
        fetchGoogleConnection();
      } else {
        setGoogleMsg({ text: `Sync error: ${result.errors.join(', ')}`, type: 'error' });
      }
    } catch {
      setGoogleMsg({ text: 'Failed to trigger synchronization.', type: 'error' });
    } finally {
      setSyncingGoogle(false);
    }
  };

  const handleResolveConflict = async (conflictId: string, resolution: string) => {
    try {
      await integrationsApi.resolveGoogleConflict(conflictId, resolution);
      setConflicts((prev) => prev.filter((c) => c.id !== conflictId));
      setGoogleMsg({ text: `Conflict resolved using ${resolution}.`, type: 'success' });
    } catch {
      setGoogleMsg({ text: 'Failed to resolve conflict.', type: 'error' });
    }
  };

  const handleSendTestEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!testEmailRecipient) return;
    setSendingTestEmail(true);
    setEmailMsg(null);
    try {
      const res = await integrationsApi.sendTestEmail(testEmailRecipient);
      if (res.success) {
        setEmailMsg({ text: `Test email sent successfully via ${res.provider}.`, type: 'success' });
        fetchEmailDeliveries();
      } else {
        setEmailMsg({ text: res.message, type: 'error' });
      }
    } catch {
      setEmailMsg({ text: 'Failed to send test email.', type: 'error' });
    } finally {
      setSendingTestEmail(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            to="/dashboard"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
            title="Back to Dashboard"
          >
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <span>Integration & Reliability Settings</span>
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/automations"
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-sm font-medium transition flex items-center gap-1.5"
          >
            <Sliders className="w-4 h-4 text-indigo-400" />
            <span>Automations</span>
          </Link>
          <Link
            to="/insights"
            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-sm font-medium transition flex items-center gap-1.5"
          >
            <Sparkles className="w-4 h-4" />
            <span>Intelligence & Insights</span>
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto p-6 space-y-8">
        {/* Google Calendar Integration Section */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm">
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className="p-3 bg-blue-500/10 text-blue-400 rounded-xl border border-blue-500/20">
                <Calendar className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-lg font-semibold text-white">Google Calendar Integration</h2>
                <p className="text-sm text-slate-400">
                  Bidirectional synchronization between DayFlow Calendar and Google Calendar with encrypted OAuth 2.0.
                </p>
              </div>
            </div>

            {googleConn ? (
              <button
                onClick={handleDisconnectGoogle}
                className="px-3 py-1.5 border border-red-500/30 text-red-400 hover:bg-red-500/10 rounded-lg text-sm font-medium transition flex items-center gap-1.5"
              >
                <Unlink className="w-4 h-4" />
                <span>Disconnect</span>
              </button>
            ) : (
              <button
                onClick={handleConnectGoogle}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition flex items-center gap-2 shadow-sm"
              >
                <Calendar className="w-4 h-4" />
                <span>Connect Google Account</span>
              </button>
            )}
          </div>

          {googleMsg && (
            <div
              className={`mt-4 p-3 rounded-lg text-sm flex items-center gap-2 ${
                googleMsg.type === 'success'
                  ? 'bg-emerald-500/10 border border-emerald-500/20 text-emerald-400'
                  : 'bg-rose-500/10 border border-rose-500/20 text-rose-400'
              }`}
            >
              {googleMsg.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
              <span>{googleMsg.text}</span>
            </div>
          )}

          {loadingGoogle ? (
            <div className="mt-6 text-sm text-slate-400 flex items-center gap-2">
              <RefreshCw className="w-4 h-4 animate-spin" />
              <span>Checking integration status...</span>
            </div>
          ) : googleConn ? (
            <div className="mt-6 border-t border-slate-800 pt-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
                <div className="bg-slate-950 p-3 rounded-lg border border-slate-800/80">
                  <span className="text-xs text-slate-400 block mb-1">Connected Account</span>
                  <span className="font-medium text-white">{googleConn.google_email}</span>
                </div>
                <div className="bg-slate-950 p-3 rounded-lg border border-slate-800/80">
                  <span className="text-xs text-slate-400 block mb-1">Sync Status</span>
                  <span className="font-medium text-emerald-400 flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {googleConn.last_sync_status}
                  </span>
                </div>
                <div className="bg-slate-950 p-3 rounded-lg border border-slate-800/80">
                  <span className="text-xs text-slate-400 block mb-1">Last Synced</span>
                  <span className="font-medium text-slate-300">
                    {googleConn.last_synced_at ? new Date(googleConn.last_synced_at).toLocaleString() : 'Never'}
                  </span>
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-300 uppercase tracking-wider block mb-2">
                  Select Target Google Calendar
                </label>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {calendars.map((cal) => (
                    <button
                      key={cal.id}
                      onClick={() => handleSelectCalendar(cal.id, cal.summary)}
                      className={`p-3 rounded-lg border text-left text-sm transition flex items-center justify-between ${
                        googleConn.selected_calendar_id === cal.id
                          ? 'border-blue-500 bg-blue-500/10 text-white'
                          : 'border-slate-800 bg-slate-950/60 text-slate-300 hover:border-slate-700'
                      }`}
                    >
                      <div>
                        <div className="font-medium">{cal.summary}</div>
                        {cal.timeZone && <div className="text-xs text-slate-500">{cal.timeZone}</div>}
                      </div>
                      {googleConn.selected_calendar_id === cal.id && (
                        <CheckCircle2 className="w-4 h-4 text-blue-400" />
                      )}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center gap-3 pt-2">
                <button
                  onClick={handleSyncGoogle}
                  disabled={syncingGoogle || !googleConn.selected_calendar_id}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition flex items-center gap-2"
                >
                  <RefreshCw className={`w-4 h-4 ${syncingGoogle ? 'animate-spin' : ''}`} />
                  <span>{syncingGoogle ? 'Synchronizing...' : 'Sync Now'}</span>
                </button>
              </div>

              {/* Sync Conflicts Section */}
              {conflicts.length > 0 && (
                <div className="mt-6 border-t border-amber-500/20 pt-4">
                  <div className="flex items-center gap-2 mb-3 text-amber-400">
                    <AlertCircle className="w-5 h-5" />
                    <h3 className="text-sm font-semibold">Synchronization Conflicts ({conflicts.length})</h3>
                  </div>
                  <p className="text-xs text-slate-400 mb-4">
                    The following events have been modified both in DayFlow and Google Calendar. Choose which version to retain:
                  </p>
                  <div className="space-y-3">
                    {conflicts.map((c) => (
                      <div key={c.id} className="p-4 bg-slate-950 rounded-xl border border-amber-500/30">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs mb-3">
                          <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                            <span className="font-semibold text-blue-400 block mb-1">Local DayFlow Version</span>
                            <div className="text-white font-medium">{String(c.local_snapshot?.title || 'Untitled')}</div>
                            <div className="text-slate-400">{String(c.local_snapshot?.description || 'No description')}</div>
                            <div className="text-slate-500 mt-1">{String(c.local_snapshot?.start_at || c.local_snapshot?.start_date || 'No date')}</div>
                          </div>
                          <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                            <span className="font-semibold text-emerald-400 block mb-1">Remote Google Version</span>
                            <div className="text-white font-medium">{String(c.remote_snapshot?.summary || 'Untitled')}</div>
                            <div className="text-slate-400">{String(c.remote_snapshot?.description || 'No description')}</div>
                            <div className="text-slate-500 mt-1">
                              {String(
                                (c.remote_snapshot?.start as Record<string, unknown> | undefined)?.dateTime ||
                                (c.remote_snapshot?.start as Record<string, unknown> | undefined)?.date ||
                                'No date'
                              )}
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() => handleResolveConflict(c.id, 'KEEP_LOCAL')}
                            className="px-3 py-1 bg-blue-600/80 hover:bg-blue-600 text-white text-xs font-medium rounded-lg transition"
                          >
                            Keep DayFlow Version
                          </button>
                          <button
                            onClick={() => handleResolveConflict(c.id, 'KEEP_GOOGLE')}
                            className="px-3 py-1 bg-emerald-600/80 hover:bg-emerald-600 text-white text-xs font-medium rounded-lg transition"
                          >
                            Keep Google Version
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>

        {/* Email Delivery & Notification Reliability Section */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm">
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className="p-3 bg-purple-500/10 text-purple-400 rounded-xl border border-purple-500/20">
                <Mail className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-lg font-semibold text-white">Email Reliability & Outbox Status</h2>
                <p className="text-sm text-slate-400">
                  Transactional outbox pattern with exponential backoff and SMTP connectivity testing.
                </p>
              </div>
            </div>
          </div>

          <form onSubmit={handleSendTestEmail} className="mt-6 flex flex-col sm:flex-row gap-3">
            <input
              type="email"
              value={testEmailRecipient}
              onChange={(e) => setTestEmailRecipient(e.target.value)}
              placeholder="Enter recipient email to verify dispatch"
              required
              className="flex-1 px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-white placeholder-slate-500 focus:outline-none focus:border-purple-500"
            />
            <button
              type="submit"
              disabled={sendingTestEmail}
              className="px-4 py-2 bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition flex items-center justify-center gap-2"
            >
              <Send className="w-4 h-4" />
              <span>{sendingTestEmail ? 'Sending...' : 'Send Test Notification'}</span>
            </button>
          </form>

          {emailMsg && (
            <div
              className={`mt-4 p-3 rounded-lg text-sm flex items-center gap-2 ${
                emailMsg.type === 'success'
                  ? 'bg-emerald-500/10 border border-emerald-500/20 text-emerald-400'
                  : 'bg-rose-500/10 border border-rose-500/20 text-rose-400'
              }`}
            >
              {emailMsg.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
              <span>{emailMsg.text}</span>
            </div>
          )}

          <div className="mt-6 border-t border-slate-800 pt-4">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-3">
              Recent Outbox Deliveries
            </h3>
            {emailDeliveries.length === 0 ? (
              <div className="text-sm text-slate-500 py-3 text-center">No recent email outbox records found.</div>
            ) : (
              <div className="divide-y divide-slate-800/60">
                {emailDeliveries.map((item) => (
                  <div key={item.id} className="py-2.5 flex items-center justify-between text-sm">
                    <div>
                      <div className="font-medium text-slate-200">{item.subject}</div>
                      <div className="text-xs text-slate-400">
                        {item.recipient_email} • {new Date(item.created_at).toLocaleString()}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-medium ${
                          item.status === 'SENT'
                            ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                            : item.status === 'PENDING'
                            ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                            : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
                        }`}
                      >
                        {item.status} ({item.attempts} attempts)
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
};
