import React from 'react';
import { useActivityLogs } from '../hooks/useActivityLogs';
import { ActivityFilters } from '../components/activity/ActivityFilters';
import { ActivityFeed } from '../components/activity/ActivityFeed';
import { History, RefreshCw } from 'lucide-react';

export const ActivityPage: React.FC = () => {
  const {
    logs,
    total,
    page,
    totalPages,
    actionFilter,
    setActionFilter,
    entityFilter,
    setEntityFilter,
    startDate,
    setStartDate,
    endDate,
    setEndDate,
    isLoading,
    error,
    setPage,
    fetchActivities,
    resetFilters,
  } = useActivityLogs();

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <History className="w-6 h-6 text-primary" />
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
              Activity Feed
            </h1>
          </div>
          <p className="text-xs text-muted-foreground mt-1">
            Audit trail and chronological history of actions across your workspace ({total} total).
          </p>
        </div>

        <button
          onClick={() => fetchActivities()}
          className="self-start sm:self-auto px-3 py-2 rounded-xl bg-card border border-border hover:bg-muted text-foreground text-xs font-medium flex items-center gap-1.5 transition-colors"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      {/* Filters */}
      <ActivityFilters
        actionFilter={actionFilter}
        setActionFilter={setActionFilter}
        entityFilter={entityFilter}
        setEntityFilter={setEntityFilter}
        startDate={startDate}
        setStartDate={setStartDate}
        endDate={endDate}
        setEndDate={setEndDate}
        onReset={resetFilters}
      />

      {/* Feed List */}
      <ActivityFeed
        logs={logs}
        isLoading={isLoading}
        error={error}
        page={page}
        totalPages={totalPages}
        onPageChange={setPage}
      />
    </div>
  );
};

