import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Sparkles,
  TrendingUp,
  Target,
  DollarSign,
  AlertTriangle,
  Lightbulb,
  ArrowLeft,
  X,
  Calendar,
  Zap,
} from 'lucide-react';
import {
  integrationsApi,
  InsightsDashboardData,
} from '../api/integrations';

export const InsightsPage: React.FC = () => {
  const [data, setData] = useState<InsightsDashboardData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await integrationsApi.getInsightsDashboard();
      setData(res);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDismissRec = async (id: string) => {
    try {
      await integrationsApi.dismissRecommendation(id);
      setData((prev: InsightsDashboardData | null) =>
        prev
          ? {
              ...prev,
              recommendations: prev.recommendations.filter((r) => r.id !== id),
            }
          : prev
      );
    } catch {
      // ignore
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
            <Sparkles className="w-5 h-5 text-indigo-400" />
            <span>Productivity & Financial Intelligence</span>
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/automations"
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-sm font-medium transition"
          >
            Automations
          </Link>
          <Link
            to="/settings/integrations"
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-sm font-medium transition"
          >
            Integration Settings
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto p-6 space-y-6">
        {loading ? (
          <div className="text-center py-20 text-slate-500 text-sm">Computing explainable intelligence metrics...</div>
        ) : !data ? (
          <div className="text-center py-20 text-slate-500 text-sm">Unable to load insights at this time.</div>
        ) : (
          <>
            {/* KPI Overview Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
                  <span>Task Completion Rate</span>
                  <TrendingUp className="w-4 h-4 text-emerald-400" />
                </div>
                <div className="text-2xl font-bold text-white">{data.productivity.completion_rate}%</div>
                <div className="text-xs text-slate-500 mt-1">
                  {data.productivity.total_completed} of {data.productivity.total_created} completed
                </div>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
                  <span>Overdue Tasks</span>
                  <AlertTriangle className="w-4 h-4 text-amber-400" />
                </div>
                <div className="text-2xl font-bold text-white">{data.productivity.overdue_count}</div>
                <div className="text-xs text-slate-500 mt-1">
                  {data.productivity.overdue_rate}% of tasks currently overdue
                </div>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
                  <span>Focus Completion</span>
                  <Zap className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="text-2xl font-bold text-white">
                  {data.productivity.focus_completion_rate ?? 0}%
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  {data.productivity.completed_focus_sessions ?? 0} completed · {data.productivity.abandoned_focus_sessions ?? 0} abandoned
                </div>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
                  <span>Weekly Calendar Load</span>
                  <Calendar className="w-4 h-4 text-purple-400" />
                </div>
                <div className="text-2xl font-bold text-white">
                  {data.productivity.calendar_workload_weekly_hours ?? 0}h
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  Scheduled across next 7 days
                </div>
              </div>
            </div>

            {/* Calendar Workload Breakdown */}
            {data.productivity.calendar_workload_daily && data.productivity.calendar_workload_daily.length > 0 && (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-base font-semibold text-white flex items-center gap-2">
                    <Calendar className="w-5 h-5 text-indigo-400" />
                    <span>7-Day Calendar Workload & Overlap Analysis</span>
                  </h2>
                  <span className="text-xs text-slate-400">
                    Total: {data.productivity.calendar_workload_weekly_hours} hours scheduled
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5">
                  {data.productivity.calendar_workload_daily.map((day) => (
                    <div
                      key={day.date}
                      className={`p-3 rounded-lg border text-center transition ${
                        day.overlapping_event_count > 0
                          ? 'bg-amber-500/10 border-amber-500/30'
                          : day.scheduled_minutes > 300
                          ? 'bg-indigo-500/10 border-indigo-500/30'
                          : 'bg-slate-950 border-slate-800'
                      }`}
                    >
                      <div className="text-[11px] text-slate-400 font-medium">{day.date}</div>
                      <div className="text-lg font-bold text-white mt-1">
                        {(day.scheduled_minutes / 60).toFixed(1)}h
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        {day.total_events} event(s)
                      </div>
                      {day.overlapping_event_count > 0 && (
                        <div className="mt-2 text-[10px] text-amber-400 bg-amber-500/20 px-1.5 py-0.5 rounded font-semibold inline-block">
                          {day.overlapping_event_count} overlap(s)
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Goal Velocity & Risk Section */}
            {data.productivity.goal_velocities && data.productivity.goal_velocities.length > 0 && (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
                <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
                  <Target className="w-5 h-5 text-purple-400" />
                  <span>Goal Velocity & Projected Completion</span>
                </h2>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                  {data.productivity.goal_velocities.map((g) => (
                    <div
                      key={g.goal_id}
                      className="bg-slate-950 border border-slate-800 rounded-xl p-4 flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-center justify-between mb-2">
                          <span className="font-semibold text-slate-200 text-sm truncate mr-2" title={g.goal_title}>
                            {g.goal_title}
                          </span>
                          {g.is_at_risk ? (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/10 text-rose-400 border border-rose-500/20 whitespace-nowrap">
                              AT RISK
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 whitespace-nowrap">
                              ON TRACK
                            </span>
                          )}
                        </div>

                        <div className="w-full bg-slate-800 rounded-full h-1.5 mb-3 overflow-hidden">
                          <div
                            className={`h-1.5 rounded-full ${g.is_at_risk ? 'bg-amber-400' : 'bg-indigo-500'}`}
                            style={{ width: `${Math.min(100, Math.max(0, g.current_progress))}%` }}
                          />
                        </div>

                        <div className="space-y-1 text-xs text-slate-400">
                          <div className="flex justify-between">
                            <span>Current Progress:</span>
                            <span className="text-slate-200 font-medium">{g.current_progress}%</span>
                          </div>
                          <div className="flex justify-between">
                            <span>Velocity:</span>
                            <span className="text-slate-200 font-medium">+{g.velocity_per_week}% / week</span>
                          </div>
                          {g.target_date && (
                            <div className="flex justify-between">
                              <span>Target Date:</span>
                              <span className="text-slate-300 font-mono text-[11px]">{g.target_date}</span>
                            </div>
                          )}
                        </div>
                      </div>

                      {g.estimated_completion_date && (
                        <div className="mt-3 pt-2 border-t border-slate-800/80 text-[11px] text-slate-400">
                          Estimated finish:{' '}
                          <span className={g.is_at_risk ? 'text-amber-400 font-medium' : 'text-slate-200'}>
                            {g.estimated_completion_date}
                          </span>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Actionable Recommendations Section */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
              <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
                <Lightbulb className="w-5 h-5 text-amber-400" />
                <span>Explainable Recommendations</span>
              </h2>

              {data.recommendations.length === 0 ? (
                <div className="text-sm text-slate-500 py-4 text-center">
                  All systems optimal! No pending recommendations.
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {data.recommendations.map((rec) => (
                    <div
                      key={rec.id}
                      className="bg-slate-950 border border-slate-800/80 rounded-xl p-4 relative flex flex-col justify-between"
                    >
                      <button
                        onClick={() => handleDismissRec(rec.id)}
                        className="absolute top-3 right-3 p-1 rounded-lg text-slate-500 hover:text-slate-300 transition"
                        title="Dismiss recommendation"
                      >
                        <X className="w-4 h-4" />
                      </button>

                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-semibold tracking-wider uppercase ${
                              rec.priority === 'HIGH'
                                ? 'bg-red-500/10 text-red-400 border border-red-500/20'
                                : 'bg-indigo-500/10 text-indigo-400 border border-indigo-500/20'
                            }`}
                          >
                            {rec.priority}
                          </span>
                          <span className="text-xs text-slate-400 font-medium">{rec.category}</span>
                        </div>
                        <h3 className="font-semibold text-slate-200 text-sm mb-1">{rec.title}</h3>
                        <p className="text-xs text-slate-400 mb-2">{rec.explanation}</p>
                        <div className="text-[11px] text-slate-500 bg-slate-900/60 p-2 rounded-lg border border-slate-800/60 mb-3">
                          <span className="text-slate-400 font-medium">Evidence:</span> {rec.evidence}
                        </div>
                      </div>

                      <div className="flex items-center justify-between text-xs pt-2 border-t border-slate-800/60">
                        <span className="text-indigo-400 font-medium flex items-center gap-1">
                          <span>Action:</span> {rec.suggested_action}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Financial Insights Section */}
            {data.finance.length > 0 && (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
                <h2 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
                  <DollarSign className="w-5 h-5 text-emerald-400" />
                  <span>Financial Health & Budget Velocity</span>
                </h2>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {data.finance.map((fin) => (
                    <div
                      key={fin.currency}
                      className="bg-slate-950 border border-slate-800/80 rounded-xl p-4 space-y-3"
                    >
                      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                        <span className="font-bold text-white text-sm">{fin.currency} Portfolio Insights</span>
                        <span
                          className={`text-xs font-medium px-2 py-0.5 rounded ${
                            fin.spending_change_pct > 15
                              ? 'bg-amber-500/10 text-amber-400'
                              : 'bg-emerald-500/10 text-emerald-400'
                          }`}
                        >
                          {fin.spending_change_pct >= 0 ? '+' : ''}
                          {fin.spending_change_pct}% MoM
                        </span>
                      </div>

                      <div className="grid grid-cols-2 gap-3 text-xs">
                        <div>
                          <span className="text-slate-500 block">Current Month Spent</span>
                          <span className="font-semibold text-slate-200 text-sm">
                            {fin.currency} {fin.monthly_spending.toFixed(2)}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500 block">Monthly Income</span>
                          <span className="font-semibold text-slate-200 text-sm">
                            {fin.currency} {fin.monthly_income.toFixed(2)}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500 block">Savings Rate</span>
                          <span className="font-semibold text-emerald-400 text-sm">
                            {fin.savings_rate_pct}%
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500 block">Top Category</span>
                          <span className="font-semibold text-slate-300 text-sm">
                            {fin.top_spending_category || 'N/A'} ({fin.currency} {fin.top_category_amount.toFixed(2)})
                          </span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
};