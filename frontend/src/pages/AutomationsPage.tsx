import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Sliders,
  Plus,
  Trash2,
  Sparkles,
  ArrowLeft,
  X,
  History,
  Layers,
} from 'lucide-react';
import {
  integrationsApi,
  AutomationRule,
  AutomationExecution,
  AutomationConditionItem,
  AutomationConditionGroup,
} from '../api/integrations';

interface TriggerOption {
  value: string;
  label: string;
  category: string;
}

const TRIGGER_OPTIONS: TriggerOption[] = [
  // Task triggers
  { value: 'TASK_CREATED', label: 'Task Created', category: 'Tasks' },
  { value: 'TASK_COMPLETED', label: 'Task Completed', category: 'Tasks' },
  { value: 'TASK_STATUS_CHANGED', label: 'Task Status Changed', category: 'Tasks' },
  { value: 'TASK_OVERDUE', label: 'Task Overdue', category: 'Tasks' },
  { value: 'TASK_DUE_SOON', label: 'Task Due Soon', category: 'Tasks' },
  // Calendar triggers
  { value: 'CALENDAR_EVENT_CREATED', label: 'Calendar Event Created', category: 'Calendar' },
  { value: 'CALENDAR_EVENT_UPDATED', label: 'Calendar Event Updated', category: 'Calendar' },
  { value: 'CALENDAR_EVENT_APPROACHING', label: 'Calendar Event Approaching', category: 'Calendar' },
  // Goal triggers
  { value: 'GOAL_COMPLETED', label: 'Goal Completed', category: 'Goals' },
  { value: 'MILESTONE_COMPLETED', label: 'Milestone Completed', category: 'Goals' },
  { value: 'GOAL_DEADLINE_APPROACHING', label: 'Goal Deadline Approaching', category: 'Goals' },
  { value: 'GOAL_AT_RISK', label: 'Goal Marked At Risk', category: 'Goals' },
  // Finance triggers
  { value: 'BUDGET_THRESHOLD_REACHED', label: 'Budget Threshold Reached', category: 'Finance' },
  { value: 'BUDGET_EXCEEDED', label: 'Budget Exceeded (100%+)', category: 'Finance' },
  { value: 'SAVINGS_GOAL_COMPLETED', label: 'Savings Goal Completed', category: 'Finance' },
  { value: 'RECURRING_TRANSACTION_GENERATED', label: 'Recurring Transaction Posted', category: 'Finance' },
  // Focus triggers
  { value: 'FOCUS_SESSION_COMPLETED', label: 'Focus Session Finished', category: 'Focus' },
  { value: 'DAILY_FOCUS_TARGET_REACHED', label: 'Daily Focus Target Reached', category: 'Focus' },
  // Scheduling triggers
  { value: 'SCHEDULED', label: 'Scheduled Check (Periodic)', category: 'Schedule' },
  { value: 'DAILY_SCHEDULE', label: 'Daily Morning Schedule', category: 'Schedule' },
  { value: 'WEEKLY_SCHEDULE', label: 'Weekly Planning Schedule', category: 'Schedule' },
  { value: 'MONTHLY_SCHEDULE', label: 'Monthly Review Schedule', category: 'Schedule' },
];

interface ActionOption {
  value: string;
  label: string;
  description: string;
}

const ACTION_OPTIONS: ActionOption[] = [
  { value: 'CREATE_NOTIFICATION', label: 'Create In-App Notification', description: 'Displays an alert in the user notification center' },
  { value: 'SEND_EMAIL', label: 'Send Outbox Email', description: 'Queues a transactional or digest email' },
  { value: 'CREATE_TASK', label: 'Create New Task', description: 'Instantiates a follow-up action item' },
  { value: 'UPDATE_TASK_PRIORITY', label: 'Update Task Priority', description: 'Elevates or lowers priority of the target task' },
  { value: 'UPDATE_TASK_STATUS', label: 'Update Task Status', description: 'Sets task to COMPLETED, IN_PROGRESS, or TODO' },
  { value: 'ADD_TASK_TO_PROJECT', label: 'Assign Task to Project', description: 'Associates task with a project container' },
  { value: 'CREATE_REMINDER', label: 'Create Reminder', description: 'Schedules a targeted reminder' },
  { value: 'CREATE_CALENDAR_EVENT', label: 'Schedule Calendar Event', description: 'Blocks out calendar time' },
  { value: 'ADD_NOTE', label: 'Create Follow-up Note', description: 'Adds an informational note' },
];

export const AutomationsPage: React.FC = () => {
  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [executions, setExecutions] = useState<AutomationExecution[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [showModal, setShowModal] = useState<boolean>(false);
  const [activeTab, setActiveTab] = useState<'rules' | 'history'>('rules');

  // Form State
  const [name, setName] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [triggerType, setTriggerType] = useState<string>('TASK_COMPLETED');

  // Condition Group State
  const [useConditionGroup, setUseConditionGroup] = useState<boolean>(false);
  const [logicalOperator, setLogicalOperator] = useState<'AND' | 'OR'>('AND');
  const [conditions, setConditions] = useState<AutomationConditionItem[]>([
    { field: 'priority', operator: 'EQUALS', value: 'HIGH' },
  ]);

  // Action State
  const [actionType, setActionType] = useState<string>('CREATE_NOTIFICATION');
  const [actionTitle, setActionTitle] = useState<string>('Automation notification');
  const [actionMessage, setActionMessage] = useState<string>('Action completed automatically');
  const [actionTargetValue, setActionTargetValue] = useState<string>('HIGH');

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [rList, eList] = await Promise.all([
        integrationsApi.getAutomationRules(),
        integrationsApi.getAutomationExecutions(30),
      ]);
      setRules(rList);
      setExecutions(eList);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const addConditionRow = () => {
    setConditions((prev) => [...prev, { field: 'status', operator: 'EQUALS', value: 'COMPLETED' }]);
  };

  const removeConditionRow = (index: number) => {
    setConditions((prev) => prev.filter((_, i) => i !== index));
  };

  const updateConditionRow = (index: number, key: keyof AutomationConditionItem, val: string) => {
    setConditions((prev) =>
      prev.map((c, i) => (i === index ? { ...c, [key]: val } : c))
    );
  };

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      // Build conditions payload
      let conditionsPayload: (AutomationConditionItem | AutomationConditionGroup)[];
      if (useConditionGroup) {
        const group: AutomationConditionGroup = {
          logical_operator: logicalOperator,
          conditions: conditions.filter((c) => c.field.trim() !== ''),
        };
        conditionsPayload = [group];
      } else {
        conditionsPayload = conditions.filter((c) => c.field.trim() !== '');
      }

      // Build action params based on action_type
      const params: Record<string, unknown> = {
        title: actionTitle,
        message: actionMessage,
      };

      if (actionType === 'UPDATE_TASK_PRIORITY') {
        params.priority = actionTargetValue;
      } else if (actionType === 'UPDATE_TASK_STATUS') {
        params.status = actionTargetValue;
      } else if (actionType === 'ADD_TASK_TO_PROJECT') {
        params.project_id = actionTargetValue;
      } else if (actionType === 'SEND_EMAIL') {
        params.recipient_email = actionTargetValue || 'user@example.com';
        params.subject = actionTitle;
        params.body = actionMessage;
      }

      await integrationsApi.createAutomationRule({
        name,
        description,
        is_active: true,
        trigger_type: triggerType,
        conditions: conditionsPayload,
        actions: [
          {
            action_type: actionType,
            params,
          },
        ],
      });

      setShowModal(false);
      setName('');
      setDescription('');
      loadData();
    } catch {
      // handle error
    }
  };

  const handleDeleteRule = async (id: string) => {
    if (!window.confirm('Delete this automation rule?')) return;
    try {
      await integrationsApi.deleteAutomationRule(id);
      loadData();
    } catch {
      // handle error
    }
  };

  const handleToggleActive = async (rule: AutomationRule) => {
    try {
      await integrationsApi.updateAutomationRule(rule.id, { is_active: !rule.is_active });
      loadData();
    } catch {
      // handle error
    }
  };

  const applyTemplate = (tmpl: {
    name: string;
    description: string;
    trigger: string;
    conditions: AutomationConditionItem[];
    useGroup?: boolean;
    logicalOp?: 'AND' | 'OR';
    action: string;
    aTitle: string;
    aMsg: string;
    aTarget?: string;
  }) => {
    setName(tmpl.name);
    setDescription(tmpl.description);
    setTriggerType(tmpl.trigger);
    setConditions(tmpl.conditions);
    setUseConditionGroup(tmpl.useGroup ?? false);
    setLogicalOperator(tmpl.logicalOp ?? 'AND');
    setActionType(tmpl.action);
    setActionTitle(tmpl.aTitle);
    setActionMessage(tmpl.aMsg);
    setActionTargetValue(tmpl.aTarget ?? '');
    setShowModal(true);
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
            <Sliders className="w-5 h-5 text-indigo-400" />
            <span>Workflow Automation Engine</span>
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => {
              setConditions([{ field: 'priority', operator: 'EQUALS', value: 'HIGH' }]);
              setUseConditionGroup(false);
              setShowModal(true);
            }}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-sm font-medium transition flex items-center gap-1.5 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            <span>Create Rule</span>
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto p-6 space-y-6">
        {/* Predefined Templates */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-amber-400" />
            <span>Cross-Module Automation Presets</span>
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <button
              onClick={() =>
                applyTemplate({
                  name: 'Overdue Task Urgency Escalator',
                  description: 'Escalates task priority to URGENT and sends an alert when a task is detected overdue',
                  trigger: 'TASK_OVERDUE',
                  conditions: [{ field: 'priority', operator: 'NOT_EQUALS', value: 'URGENT' }],
                  action: 'UPDATE_TASK_PRIORITY',
                  aTitle: 'Overdue Task Escalated',
                  aMsg: 'Task deadline elapsed without completion.',
                  aTarget: 'URGENT',
                })
              }
              className="p-3 bg-slate-950/60 hover:bg-slate-800/60 border border-slate-800 rounded-lg text-left text-xs transition"
            >
              <div className="font-medium text-slate-200 mb-1">Overdue Urgency Escalator</div>
              <div className="text-slate-400">Escalate priority to URGENT when tasks become overdue.</div>
            </button>

            <button
              onClick={() =>
                applyTemplate({
                  name: 'Goal Risk Notification Alert',
                  description: 'Notifies when an active goal falls behind velocity schedule',
                  trigger: 'GOAL_AT_RISK',
                  conditions: [{ field: 'status', operator: 'EQUALS', value: 'ACTIVE' }],
                  action: 'CREATE_NOTIFICATION',
                  aTitle: 'Goal Velocity Lagging',
                  aMsg: 'Goal current pace is below target deadline requirements.',
                })
              }
              className="p-3 bg-slate-950/60 hover:bg-slate-800/60 border border-slate-800 rounded-lg text-left text-xs transition"
            >
              <div className="font-medium text-slate-200 mb-1">Goal Risk Alert</div>
              <div className="text-slate-400">Generates instant in-app alerts whenever a goal is flagged at risk.</div>
            </button>

            <button
              onClick={() =>
                applyTemplate({
                  name: 'Budget Exceeded Warning Email',
                  description: 'Queues email alert whenever spending crosses 100% of category allowance',
                  trigger: 'BUDGET_EXCEEDED',
                  conditions: [
                    { field: 'threshold', operator: 'GREATER_THAN_OR_EQUAL', value: '100' },
                    { field: 'currency', operator: 'NOT_EQUALS', value: '' },
                  ],
                  useGroup: true,
                  logicalOp: 'AND',
                  action: 'SEND_EMAIL',
                  aTitle: 'Critical Budget Alert: Category Exceeded',
                  aMsg: 'Your category budget limit has been reached.',
                  aTarget: 'user@example.com',
                })
              }
              className="p-3 bg-slate-950/60 hover:bg-slate-800/60 border border-slate-800 rounded-lg text-left text-xs transition"
            >
              <div className="font-medium text-slate-200 mb-1">Budget Exceeded Email Alert</div>
              <div className="text-slate-400">Queues an email via outbox when category budget hits 100%.</div>
            </button>
          </div>
        </div>

        {/* Tab switcher */}
        <div className="flex border-b border-slate-800 text-sm">
          <button
            onClick={() => setActiveTab('rules')}
            className={`px-4 py-2 font-medium border-b-2 transition ${
              activeTab === 'rules'
                ? 'border-indigo-500 text-white'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            Active Rules ({rules.length})
          </button>
          <button
            onClick={() => setActiveTab('history')}
            className={`px-4 py-2 font-medium border-b-2 transition flex items-center gap-1.5 ${
              activeTab === 'history'
                ? 'border-indigo-500 text-white'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <History className="w-4 h-4" />
            <span>Execution History</span>
          </button>
        </div>

        {activeTab === 'rules' ? (
          loading ? (
            <div className="text-center py-12 text-slate-500 text-sm">Loading automation rules...</div>
          ) : rules.length === 0 ? (
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400">
              <Sliders className="w-8 h-8 text-slate-600 mx-auto mb-2" />
              <p className="font-medium text-slate-300">No automation rules configured yet.</p>
              <p className="text-xs text-slate-500 mt-1">Choose a preset above or click Create Rule to get started.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3">
              {rules.map((r) => (
                <div
                  key={r.id}
                  className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex items-center justify-between"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-white text-base">{r.name}</span>
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-medium ${
                          r.is_active
                            ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                            : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        {r.is_active ? 'Active' : 'Disabled'}
                      </span>
                    </div>
                    {r.description && <div className="text-xs text-slate-400 mt-1">{r.description}</div>}
                    <div className="text-xs text-slate-500 mt-2 flex items-center gap-3">
                      <span>Trigger: <strong className="text-slate-300">{r.trigger_type}</strong></span>
                      <span>•</span>
                      <span>Actions: <strong className="text-slate-300">{r.actions.map(a => a.action_type).join(', ')}</strong></span>
                      <span>•</span>
                      <span>Executed: {r.execution_count} time(s)</span>
                      {r.last_triggered_at && (
                        <>
                          <span>•</span>
                          <span>Last: {new Date(r.last_triggered_at).toLocaleString()}</span>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleToggleActive(r)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                        r.is_active
                          ? 'border border-amber-500/30 text-amber-400 hover:bg-amber-500/10'
                          : 'border border-emerald-500/30 text-emerald-400 hover:bg-emerald-500/10'
                      }`}
                    >
                      {r.is_active ? 'Disable' : 'Enable'}
                    </button>
                    <button
                      onClick={() => handleDeleteRule(r.id)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition"
                      title="Delete rule"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )
        ) : (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
            {executions.length === 0 ? (
              <div className="text-center py-8 text-slate-500 text-sm">No executions logged yet.</div>
            ) : (
              <div className="divide-y divide-slate-800">
                {executions.map((e) => (
                  <div key={e.id} className="py-3 flex items-center justify-between text-sm">
                    <div>
                      <div className="font-medium text-slate-200">
                        {e.trigger_event} {e.dedup_key && <span className="text-xs text-slate-500 font-mono">({e.dedup_key})</span>}
                      </div>
                      <div className="text-xs text-slate-400">
                        {new Date(e.created_at).toLocaleString()} • {e.execution_time_ms}ms
                      </div>
                      {e.error_message && <div className="text-xs text-rose-400 mt-1">{e.error_message}</div>}
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded text-xs font-medium ${
                        e.status === 'SUCCESS'
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                          : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
                      }`}
                    >
                      {e.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Modal Rule Builder */}
        {showModal && (
          <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
            <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-xl w-full p-6 shadow-xl max-h-[90vh] overflow-y-auto">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <Sliders className="w-4 h-4 text-indigo-400" />
                  <span>Configure Automation Rule</span>
                </h3>
                <button
                  onClick={() => setShowModal(false)}
                  className="p-1 rounded-lg text-slate-400 hover:text-white"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <form onSubmit={handleCreateRule} className="space-y-4 text-sm">
                <div>
                  <label className="text-xs text-slate-400 block mb-1">Rule Name</label>
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Escalate Overdue Tasks to Urgent"
                    className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                  />
                </div>

                <div>
                  <label className="text-xs text-slate-400 block mb-1">Description (Optional)</label>
                  <input
                    type="text"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Describe the workflow triggers and targets"
                    className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs text-slate-400 block mb-1">Trigger Event</label>
                    <select
                      value={triggerType}
                      onChange={(e) => setTriggerType(e.target.value)}
                      className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                    >
                      {TRIGGER_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          [{opt.category}] {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="text-xs text-slate-400 block mb-1">Action Type</label>
                    <select
                      value={actionType}
                      onChange={(e) => setActionType(e.target.value)}
                      className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                    >
                      {ACTION_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Condition Groups & Logical Operators */}
                <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl space-y-3">
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                      <Layers className="w-3.5 h-3.5 text-indigo-400" />
                      <span>Execution Conditions</span>
                    </label>
                    <div className="flex items-center gap-3">
                      <label className="text-xs text-slate-400 flex items-center gap-1.5 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={useConditionGroup}
                          onChange={(e) => setUseConditionGroup(e.target.checked)}
                          className="rounded border-slate-700 text-indigo-600 focus:ring-0"
                        />
                        <span>Group with Operator</span>
                      </label>
                      {useConditionGroup && (
                        <div className="flex rounded-md overflow-hidden border border-slate-700 text-xs">
                          <button
                            type="button"
                            onClick={() => setLogicalOperator('AND')}
                            className={`px-2 py-0.5 ${
                              logicalOperator === 'AND'
                                ? 'bg-indigo-600 text-white font-bold'
                                : 'bg-slate-800 text-slate-400'
                            }`}
                          >
                            AND
                          </button>
                          <button
                            type="button"
                            onClick={() => setLogicalOperator('OR')}
                            className={`px-2 py-0.5 ${
                              logicalOperator === 'OR'
                                ? 'bg-indigo-600 text-white font-bold'
                                : 'bg-slate-800 text-slate-400'
                            }`}
                          >
                            OR
                          </button>
                        </div>
                      )}
                    </div>
                  </div>

                  {conditions.map((c, idx) => (
                    <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                      <input
                        type="text"
                        value={c.field}
                        onChange={(e) => updateConditionRow(idx, 'field', e.target.value)}
                        placeholder="field (e.g. priority)"
                        className="col-span-4 px-2.5 py-1.5 bg-slate-900 border border-slate-800 rounded text-xs text-white"
                      />
                      <select
                        value={c.operator}
                        onChange={(e) => updateConditionRow(idx, 'operator', e.target.value)}
                        className="col-span-3 px-2 py-1.5 bg-slate-900 border border-slate-800 rounded text-xs text-white"
                      >
                        <option value="EQUALS">EQUALS</option>
                        <option value="NOT_EQUALS">NOT EQUALS</option>
                        <option value="GREATER_THAN">&gt;</option>
                        <option value="GREATER_THAN_OR_EQUAL">&gt;=</option>
                        <option value="LESS_THAN">&lt;</option>
                        <option value="LESS_THAN_OR_EQUAL">&lt;=</option>
                        <option value="CONTAINS">CONTAINS</option>
                      </select>
                      <input
                        type="text"
                        value={String(c.value)}
                        onChange={(e) => updateConditionRow(idx, 'value', e.target.value)}
                        placeholder="value (e.g. HIGH)"
                        className="col-span-4 px-2.5 py-1.5 bg-slate-900 border border-slate-800 rounded text-xs text-white"
                      />
                      <button
                        type="button"
                        onClick={() => removeConditionRow(idx)}
                        disabled={conditions.length === 1}
                        className="col-span-1 p-1 text-slate-500 hover:text-red-400 disabled:opacity-30"
                      >
                        <X className="w-3.5 h-3.5 mx-auto" />
                      </button>
                    </div>
                  ))}

                  <button
                    type="button"
                    onClick={addConditionRow}
                    className="text-xs text-indigo-400 hover:text-indigo-300 font-medium flex items-center gap-1"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Condition Clause</span>
                  </button>
                </div>

                {/* Action Parameters */}
                <div className="space-y-3 pt-1">
                  <div>
                    <label className="text-xs text-slate-400 block mb-1">
                      {actionType === 'SEND_EMAIL' ? 'Email Subject' : 'Action Title / Subject'}
                    </label>
                    <input
                      type="text"
                      required
                      value={actionTitle}
                      onChange={(e) => setActionTitle(e.target.value)}
                      className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                    />
                  </div>

                  <div>
                    <label className="text-xs text-slate-400 block mb-1">
                      {actionType === 'SEND_EMAIL' ? 'Email Content / Body' : 'Message / Details'}
                    </label>
                    <textarea
                      rows={2}
                      value={actionMessage}
                      onChange={(e) => setActionMessage(e.target.value)}
                      className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                    />
                  </div>

                  {(actionType === 'UPDATE_TASK_PRIORITY' ||
                    actionType === 'UPDATE_TASK_STATUS' ||
                    actionType === 'ADD_TASK_TO_PROJECT' ||
                    actionType === 'SEND_EMAIL') && (
                    <div>
                      <label className="text-xs text-slate-400 block mb-1">
                        {actionType === 'UPDATE_TASK_PRIORITY'
                          ? 'Target Priority (LOW, MEDIUM, HIGH, URGENT)'
                          : actionType === 'UPDATE_TASK_STATUS'
                          ? 'Target Status (TODO, IN_PROGRESS, COMPLETED)'
                          : actionType === 'ADD_TASK_TO_PROJECT'
                          ? 'Target Project ID'
                          : 'Recipient Email Address'}
                      </label>
                      <input
                        type="text"
                        value={actionTargetValue}
                        onChange={(e) => setActionTargetValue(e.target.value)}
                        placeholder={
                          actionType === 'UPDATE_TASK_PRIORITY'
                            ? 'URGENT'
                            : actionType === 'UPDATE_TASK_STATUS'
                            ? 'COMPLETED'
                            : actionType === 'ADD_TASK_TO_PROJECT'
                            ? 'project-uuid'
                            : 'recipient@example.com'
                        }
                        className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-white"
                      />
                    </div>
                  )}
                </div>

                <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
                  <button
                    type="button"
                    onClick={() => setShowModal(false)}
                    className="px-4 py-2 border border-slate-800 rounded-lg text-slate-400 hover:text-white"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg font-medium"
                  >
                    Save Rule
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};