import React, { useEffect, useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { calendarApi } from '../api/calendar';
import {
  CalendarEventCreatePayload,
  CalendarEventItem,
  CalendarEventUpdatePayload,
  CalendarFeedItem,
  CalendarViewMode,
  ScheduleTaskPayload,
} from '../types/calendar';
import { CalendarToolbar } from '../components/calendar/CalendarToolbar';
import { getLocalTimezone } from '../utils/timezone';
import { MonthView } from '../components/calendar/MonthView';
import { WeekView } from '../components/calendar/WeekView';
import { DayView } from '../components/calendar/DayView';
import { CalendarEventModal } from '../components/calendar/CalendarEventModal';
import { TaskSchedulingModal } from '../components/calendar/TaskSchedulingModal';
import { CalendarFilterDrawer, CalendarFilterState } from '../components/calendar/CalendarFilterDrawer';
import { RefreshCw, AlertCircle } from 'lucide-react';

export const CalendarPage: React.FC = () => {
  const navigate = useNavigate();

  const [currentDate, setCurrentDate] = useState<Date>(new Date());
  const [viewMode, setViewMode] = useState<CalendarViewMode>('month');

  const [items, setItems] = useState<CalendarFeedItem[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Modals state
  const [isEventModalOpen, setIsEventModalOpen] = useState(false);
  const [editingEvent, setEditingEvent] = useState<CalendarEventItem | null>(null);
  const [prefillDate, setPrefillDate] = useState<Date | null>(null);

  const [isSchedulingModalOpen, setIsSchedulingModalOpen] = useState(false);
  const [isFilterDrawerOpen, setIsFilterDrawerOpen] = useState(false);

  // Filters state
  const [filters, setFilters] = useState<CalendarFilterState>({
    includeTasks: true,
    includeEvents: true,
    projectId: null,
    categoryId: null,
    status: null,
    priority: null,
    recurringOnly: false,
  });

  // Calculate count of active filters (excluding default inclusions)
  const activeFilterCount =
    (filters.projectId ? 1 : 0) +
    (filters.categoryId ? 1 : 0) +
    (filters.status ? 1 : 0) +
    (filters.priority ? 1 : 0) +
    (filters.recurringOnly ? 1 : 0) +
    (!filters.includeTasks ? 1 : 0) +
    (!filters.includeEvents ? 1 : 0);

  // Request race-condition counter
  const requestIdRef = useRef<number>(0);

  // Derive visible range from current date and view mode
  const calculateVisibleRange = useCallback((): { start: Date; end: Date } => {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    if (viewMode === 'month') {
      const start = new Date(year, month, 1, 0, 0, 0);
      const day = start.getDay();
      const diff = (day === 0 ? -6 : 1) - day;
      start.setDate(start.getDate() + (diff > 0 ? diff - 7 : diff));

      const end = new Date(start);
      end.setDate(start.getDate() + 42); // 6 weeks * 7 days
      return { start, end };
    }

    if (viewMode === 'week') {
      const d = new Date(currentDate);
      const day = d.getDay();
      const diff = d.getDate() - day + (day === 0 ? -6 : 1);
      const start = new Date(d.getFullYear(), d.getMonth(), diff, 0, 0, 0);
      const end = new Date(start);
      end.setDate(start.getDate() + 7);
      return { start, end };
    }

    // Day view
    const start = new Date(currentDate.getFullYear(), currentDate.getMonth(), currentDate.getDate(), 0, 0, 0);
    const end = new Date(start);
    end.setDate(start.getDate() + 1);
    return { start, end };
  }, [currentDate, viewMode]);

  const fetchFeed = useCallback(async () => {
    const currentReqId = ++requestIdRef.current;
    setIsLoading(true);
    setError(null);

    const { start, end } = calculateVisibleRange();
    const tz = getLocalTimezone();

    try {
      const response = await calendarApi.getFeed({
        start: start.toISOString(),
        end: end.toISOString(),
        timezone: tz,
        include_tasks: filters.includeTasks,
        include_events: filters.includeEvents,
        project_id: filters.projectId || undefined,
        category_id: filters.categoryId || undefined,
        status: filters.status || undefined,
        priority: filters.priority || undefined,
        recurring_only: filters.recurringOnly ? true : undefined,
      });

      if (currentReqId === requestIdRef.current) {
        setItems(Array.isArray(response?.items) ? response.items : []);
      }
    } catch {
      if (currentReqId === requestIdRef.current) {
        setError('Failed to load calendar feed. Please try again.');
      }
    } finally {
      if (currentReqId === requestIdRef.current) {
        setIsLoading(false);
      }
    }
  }, [calculateVisibleRange, filters]);

  useEffect(() => {
    fetchFeed();
  }, [fetchFeed]);

  // Period navigation
  const handlePrev = () => {
    const next = new Date(currentDate);
    if (viewMode === 'month') {
      next.setMonth(next.getMonth() - 1);
    } else if (viewMode === 'week') {
      next.setDate(next.getDate() - 7);
    } else {
      next.setDate(next.getDate() - 1);
    }
    setCurrentDate(next);
  };

  const handleNext = () => {
    const next = new Date(currentDate);
    if (viewMode === 'month') {
      next.setMonth(next.getMonth() + 1);
    } else if (viewMode === 'week') {
      next.setDate(next.getDate() + 7);
    } else {
      next.setDate(next.getDate() + 1);
    }
    setCurrentDate(next);
  };

  const handleToday = () => {
    setCurrentDate(new Date());
  };

  const handleSelectDate = (date: Date) => {
    setCurrentDate(date);
    setViewMode('day');
  };

  // Slot and Item Click Handlers
  const handleSlotClick = (date: Date) => {
    setEditingEvent(null);
    setPrefillDate(date);
    setIsEventModalOpen(true);
  };

  const handleItemClick = (item: CalendarFeedItem) => {
    if (item.type === 'event') {
      setEditingEvent(item as CalendarEventItem);
      setPrefillDate(null);
      setIsEventModalOpen(true);
    } else {
      // Navigate to task details
      navigate(`/tasks/${item.id}`);
    }
  };

  // Event Modal Save/Delete callbacks
  const handleSaveEvent = async (
    payload: CalendarEventCreatePayload | CalendarEventUpdatePayload,
    eventId?: string
  ) => {
    if (eventId) {
      await calendarApi.updateEvent(eventId, payload as CalendarEventUpdatePayload);
    } else {
      await calendarApi.createEvent(payload as CalendarEventCreatePayload);
    }
    fetchFeed();
  };

  const handleDeleteEvent = async (eventId: string) => {
    await calendarApi.deleteEvent(eventId);
    fetchFeed();
  };

  // Task Scheduling callback
  const handleScheduleTask = async (payload: ScheduleTaskPayload) => {
    await calendarApi.scheduleTask(payload);
    fetchFeed();
  };

  return (
    <div className="space-y-6">
      {/* Calendar Toolbar */}
      <CalendarToolbar
        currentDate={currentDate}
        viewMode={viewMode}
        onViewModeChange={setViewMode}
        onPrev={handlePrev}
        onNext={handleNext}
        onToday={handleToday}
        onNewEvent={() => {
          setEditingEvent(null);
          setPrefillDate(new Date());
          setIsEventModalOpen(true);
        }}
        onScheduleTask={() => {
          setPrefillDate(new Date());
          setIsSchedulingModalOpen(true);
        }}
        onOpenFilters={() => setIsFilterDrawerOpen(true)}
        activeFilterCount={activeFilterCount}
      />

      {/* Error state banner with retry */}
      {error && (
        <div className="p-4 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-sm flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 flex-shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={fetchFeed}
            className="px-3 py-1 rounded-lg bg-destructive/15 hover:bg-destructive/25 text-destructive text-xs font-semibold transition-colors"
          >
            Retry
          </button>
        </div>
      )}

      {/* Loading Skeleton */}
      {isLoading ? (
        <div className="p-12 text-center bg-card border border-border rounded-2xl flex flex-col items-center justify-center space-y-3">
          <RefreshCw className="w-8 h-8 text-primary animate-spin" />
          <p className="text-sm text-muted-foreground">Loading your schedule...</p>
        </div>
      ) : (
          <div>
            {viewMode === 'month' && (
              <MonthView
                currentDate={currentDate}
                items={items}
                onSelectDate={handleSelectDate}
                onSlotClick={handleSlotClick}
                onItemClick={handleItemClick}
              />
            )}
            {viewMode === 'week' && (
              <WeekView
                currentDate={currentDate}
                items={items}
                onSelectDate={handleSelectDate}
                onSlotClick={handleSlotClick}
                onItemClick={handleItemClick}
              />
            )}
            {viewMode === 'day' && (
              <DayView
                currentDate={currentDate}
                items={items}
                onSlotClick={handleSlotClick}
                onItemClick={handleItemClick}
              />
            )}
          </div>
        )}

      {/* Event Create / Edit Modal */}
      <CalendarEventModal
        isOpen={isEventModalOpen}
        event={editingEvent}
        prefillDate={prefillDate}
        onClose={() => setIsEventModalOpen(false)}
        onSave={handleSaveEvent}
        onDelete={handleDeleteEvent}
      />

      {/* Task Scheduling Modal */}
      <TaskSchedulingModal
        isOpen={isSchedulingModalOpen}
        prefillDate={prefillDate}
        onClose={() => setIsSchedulingModalOpen(false)}
        onSchedule={handleScheduleTask}
      />

      {/* Filter Drawer */}
      <CalendarFilterDrawer
        isOpen={isFilterDrawerOpen}
        filters={filters}
        onClose={() => setIsFilterDrawerOpen(false)}
        onApplyFilters={(newFilters) => setFilters(newFilters)}
        onResetFilters={() =>
          setFilters({
            includeTasks: true,
            includeEvents: true,
            projectId: null,
            categoryId: null,
            status: null,
            priority: null,
            recurringOnly: false,
          })
        }
      />
    </div>
  );
};
