import React, { useCallback, useEffect, useRef, useState } from 'react';
import { BarChart3, AlertCircle, RefreshCw } from 'lucide-react';
import { analyticsApi } from '../api/analytics';
import {
  ProductivityOverviewResponse,
  ProductivityTrendsResponse,
  ConsistencyAnalyticsResponse,
  ProjectAnalyticsResponse,
  CategoryAnalyticsResponse,
  WorkloadAnalyticsResponse,
  RecurringAnalyticsResponse,
} from '../types/analytics';
import { AnalyticsOverviewCards } from '../components/analytics/AnalyticsOverviewCards';
import { CompletionTrendChart } from '../components/analytics/CompletionTrendChart';
import { ProductivityHeatmap } from '../components/analytics/ProductivityHeatmap';
import { ProjectPerformanceSection } from '../components/analytics/ProjectPerformanceSection';
import { CategoryBreakdownSection } from '../components/analytics/CategoryBreakdownSection';
import { WorkloadSection } from '../components/analytics/WorkloadSection';
import { RecurringInsightsSection } from '../components/analytics/RecurringInsightsSection';
import {
  AnalyticsDateFilter,
  DateRangePreset,
  AggregationInterval,
} from '../components/analytics/AnalyticsDateFilter';

export const AnalyticsPage: React.FC = () => {

  // Filters state
  const [preset, setPreset] = useState<DateRangePreset>('30d');
  const [interval, setInterval] = useState<AggregationInterval>('daily');
  const [timezone, setTimezone] = useState<string>('Asia/Kolkata');
  const [customStartDate, setCustomStartDate] = useState<string>('');
  const [customEndDate, setCustomEndDate] = useState<string>('');

  // Analytics datasets
  const [overview, setOverview] = useState<ProductivityOverviewResponse | null>(null);
  const [trends, setTrends] = useState<ProductivityTrendsResponse | null>(null);
  const [consistency, setConsistency] = useState<ConsistencyAnalyticsResponse | null>(null);
  const [projectsData, setProjectsData] = useState<ProjectAnalyticsResponse | null>(null);
  const [categoriesData, setCategoriesData] = useState<CategoryAnalyticsResponse | null>(null);
  const [workloadData, setWorkloadData] = useState<WorkloadAnalyticsResponse | null>(null);
  const [recurringData, setRecurringData] = useState<RecurringAnalyticsResponse | null>(null);

  // Loading and error states
  const [loading, setLoading] = useState<boolean>(true);
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Race condition guard: track latest request id
  const requestIdRef = useRef<number>(0);

  // Helper to derive query params based on preset
  const getFilterParams = useCallback(() => {
    let days: number | undefined;
    let start_date: string | undefined;
    let end_date: string | undefined;

    if (preset === '7d') days = 7;
    else if (preset === '30d') days = 30;
    else if (preset === '90d') days = 90;
    else if (preset === 'custom') {
      if (customStartDate) start_date = customStartDate;
      if (customEndDate) end_date = customEndDate;
    }

    return { days, start_date, end_date };
  }, [preset, customStartDate, customEndDate]);

  // Fetch all endpoints concurrently without full-page cascade failures
  const fetchAllAnalytics = useCallback(async () => {
    const currentReqId = ++requestIdRef.current;
    setLoading(true);
    const newErrors: Record<string, string> = {};
    const { days, start_date, end_date } = getFilterParams();

    // 1. Overview
    const pOverview = analyticsApi
      .getOverview({ days, start_date, end_date })
      .then((data) => {
        if (currentReqId === requestIdRef.current) setOverview(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.overview = err?.response?.data?.detail || 'Failed to load overview KPIs.';
        }
      });

    // 2. Trends
    const pTrends = analyticsApi
      .getTrends({
        interval,
        days,
        start_date,
        end_date,
        timezone,
      })
      .then((data) => {
        if (currentReqId === requestIdRef.current) setTrends(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.trends = err?.response?.data?.detail || 'Failed to load trends data.';
        }
      });

    // 3. Consistency
    const pConsistency = analyticsApi
      .getConsistency(timezone)
      .then((data) => {
        if (currentReqId === requestIdRef.current) setConsistency(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.consistency =
            err?.response?.data?.detail || 'Failed to load consistency streaks.';
        }
      });

    // 4. Projects
    const pProjects = analyticsApi
      .getProjects()
      .then((data) => {
        if (currentReqId === requestIdRef.current) setProjectsData(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.projects =
            err?.response?.data?.detail || 'Failed to load project analytics.';
        }
      });

    // 5. Categories
    const pCategories = analyticsApi
      .getCategories()
      .then((data) => {
        if (currentReqId === requestIdRef.current) setCategoriesData(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.categories =
            err?.response?.data?.detail || 'Failed to load category analytics.';
        }
      });

    // 6. Workload
    const pWorkload = analyticsApi
      .getWorkload(timezone)
      .then((data) => {
        if (currentReqId === requestIdRef.current) setWorkloadData(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.workload =
            err?.response?.data?.detail || 'Failed to load workload distribution.';
        }
      });

    // 7. Recurring
    const pRecurring = analyticsApi
      .getRecurring(timezone)
      .then((data) => {
        if (currentReqId === requestIdRef.current) setRecurringData(data);
      })
      .catch((err) => {
        if (currentReqId === requestIdRef.current) {
          newErrors.recurring =
            err?.response?.data?.detail || 'Failed to load recurring task adherence.';
        }
      });

    await Promise.allSettled([
      pOverview,
      pTrends,
      pConsistency,
      pProjects,
      pCategories,
      pWorkload,
      pRecurring,
    ]);

    if (currentReqId === requestIdRef.current) {
      setErrors(newErrors);
      setLoading(false);
    }
  }, [getFilterParams, interval, timezone]);

  useEffect(() => {
    fetchAllAnalytics();
  }, [fetchAllAnalytics]);

  const hasAnyErrors = Object.keys(errors).length > 0;

  return (
    <div className="space-y-6">
      {/* Page Title & Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-primary" />
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
              Productivity Analytics & Insights
            </h1>
          </div>
          <p className="text-xs text-muted-foreground mt-1">
            Comprehensive task completion rates, workload distribution, habit consistency, and recurring adherence.
          </p>
        </div>
      </div>

      {/* Global Error Banner if any individual endpoint fails */}
      {hasAnyErrors && (
        <div className="p-4 rounded-2xl bg-destructive/10 border border-destructive/20 flex items-start justify-between gap-3 text-xs text-destructive">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">
                Some analytics widgets could not be fully loaded:
              </p>
              <ul className="list-disc list-inside mt-1 space-y-0.5 opacity-90">
                {Object.entries(errors).map(([k, msg]) => (
                  <li key={k}>
                    <span className="capitalize">{k}</span>: {msg}
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <button
            onClick={fetchAllAnalytics}
            className="px-3 py-1 rounded-lg bg-destructive/15 hover:bg-destructive/25 text-destructive border border-destructive/30 text-xs font-medium flex items-center gap-1 shrink-0 transition-colors"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Retry</span>
          </button>
        </div>
      )}

        {/* Filters and Controls */}
        <AnalyticsDateFilter
          preset={preset}
          onPresetChange={setPreset}
          customStartDate={customStartDate}
          onCustomStartDateChange={setCustomStartDate}
          customEndDate={customEndDate}
          onCustomEndDateChange={setCustomEndDate}
          interval={interval}
          onIntervalChange={setInterval}
          timezone={timezone}
          onTimezoneChange={setTimezone}
          onRefresh={fetchAllAnalytics}
          loading={loading}
        />

        {/* Section A: Overview KPI Cards */}
        <AnalyticsOverviewCards overview={overview} loading={loading} />

        {/* Section B: Productivity Trends Chart */}
        <CompletionTrendChart trends={trends} loading={loading} />

        {/* Section C: Productivity Consistency & Streaks */}
        <ProductivityHeatmap consistency={consistency} loading={loading} />

        {/* Section D & E: Project Performance & Category Breakdown */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <ProjectPerformanceSection projectsData={projectsData} loading={loading} />
          <CategoryBreakdownSection categoriesData={categoriesData} loading={loading} />
        </div>

        {/* Section F: Workload & Deadline Horizons */}
        <WorkloadSection workloadData={workloadData} loading={loading} />

      {/* Section G: Recurring Task Insights */}
      <RecurringInsightsSection recurringData={recurringData} loading={loading} />
    </div>
  );
};

