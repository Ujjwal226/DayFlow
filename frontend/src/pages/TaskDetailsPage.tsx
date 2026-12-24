import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { tasksApi } from '../api/tasks';
import { categoriesApi } from '../api/categories';
import { tagsApi } from '../api/tags';
import { subtasksApi } from '../api/subtasks';
import { Task, TaskCreatePayload } from '../types/task';
import { Category } from '../types/category';
import { Tag } from '../types/tag';
import { SubtaskCreatePayload, SubtaskUpdatePayload } from '../types/subtask';
import { TaskPriorityBadge } from '../components/tasks/TaskPriorityBadge';
import { TaskStatusBadge } from '../components/tasks/TaskStatusBadge';
import { CategoryBadge } from '../components/categories/CategoryBadge';
import { TagBadge } from '../components/tags/TagBadge';
import { SubtaskProgress } from '../components/tasks/SubtaskProgress';
import { SubtaskList } from '../components/tasks/SubtaskList';
import { ActivityTimeline } from '../components/activity/ActivityTimeline';
import { TaskFormModal } from '../components/tasks/TaskForm';
import {
  ArrowLeft,
  Calendar,
  Clock,
  Copy,
  Archive,
  ArchiveRestore,
  Trash2,
  Edit2,
  AlertTriangle,
  Loader2,
  CheckCircle2,
} from 'lucide-react';

export const TaskDetailsPage: React.FC = () => {
  const { taskId } = useParams<{ taskId: string }>();
  const navigate = useNavigate();

  const [task, setTask] = useState<Task | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [tags, setTags] = useState<Tag[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const fetchTask = React.useCallback(async () => {
    if (!taskId) return;
    setIsLoading(true);
    setError(null);
    try {
      const [taskData, catsData, tagsData] = await Promise.all([
        tasksApi.getTask(taskId),
        categoriesApi.listCategories(),
        tagsApi.listTags(),
      ]);
      setTask(taskData);
      setCategories(catsData);
      setTags(tagsData);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Task not found.';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [taskId]);

  useEffect(() => {
    fetchTask();
  }, [fetchTask]);

  const handleUpdate = async (payload: TaskCreatePayload) => {
    if (!task) return;
    const updated = await tasksApi.updateTask(task.id, payload);
    setTask(updated);
  };

  const handleDuplicate = async () => {
    if (!task) return;
    const dup = await tasksApi.duplicateTask(task.id);
    navigate(`/tasks/${dup.id}`);
  };

  const handleArchiveToggle = async () => {
    if (!task) return;
    if (task.is_archived) {
      const restored = await tasksApi.restoreTask(task.id);
      setTask(restored);
    } else {
      const archived = await tasksApi.archiveTask(task.id);
      setTask(archived);
    }
  };

  const handleDelete = async () => {
    if (!task) return;
    setIsDeleting(true);
    try {
      await tasksApi.deleteTask(task.id);
      navigate('/tasks');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to delete task.';
      setError(msg);
      setIsDeleting(false);
    }
  };

  // Subtasks Handlers
  const handleCreateSubtask = async (parentTaskId: string, payload: SubtaskCreatePayload) => {
    await subtasksApi.createSubtask(parentTaskId, payload);
    const refreshed = await tasksApi.getTask(parentTaskId);
    setTask(refreshed);
  };

  const handleUpdateSubtask = async (subtaskId: string, payload: SubtaskUpdatePayload) => {
    await subtasksApi.updateSubtask(subtaskId, payload);
    if (task) {
      const refreshed = await tasksApi.getTask(task.id);
      setTask(refreshed);
    }
  };

  const handleDeleteSubtask = async (subtaskId: string) => {
    await subtasksApi.deleteSubtask(subtaskId);
    if (task) {
      const refreshed = await tasksApi.getTask(task.id);
      setTask(refreshed);
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'Not set';
    return new Date(dateStr).toLocaleString(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-20 text-muted-foreground">
        <Loader2 className="w-8 h-8 text-primary animate-spin" />
      </div>
    );
  }

  if (error || !task) {
    return (
      <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
        <div className="p-6 rounded-2xl bg-destructive/10 border border-destructive/20 text-destructive max-w-md w-full">
          <AlertTriangle className="w-8 h-8 mx-auto mb-2" />
          <h2 className="text-base font-semibold text-foreground mb-1">Unable to Load Task</h2>
          <p className="text-xs text-muted-foreground mb-4">{error || 'Task not found or access restricted.'}</p>
          <Link
            to="/tasks"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-card border border-border hover:bg-muted text-foreground text-xs font-medium transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Return to Tasks</span>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/tasks"
          className="inline-flex items-center gap-2 text-muted-foreground hover:text-foreground text-xs font-medium transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Tasks</span>
        </Link>

        <div className="flex items-center flex-wrap gap-2">
          <button
            onClick={() => setIsEditModalOpen(true)}
            className="px-3 py-1.5 rounded-lg bg-card hover:bg-muted text-foreground text-xs font-medium border border-border transition-colors flex items-center gap-1.5"
          >
            <Edit2 className="w-3.5 h-3.5" />
            <span>Edit</span>
          </button>
          <button
            onClick={handleDuplicate}
            className="px-3 py-1.5 rounded-lg bg-card hover:bg-muted text-foreground text-xs font-medium border border-border transition-colors flex items-center gap-1.5"
          >
            <Copy className="w-3.5 h-3.5" />
            <span>Duplicate</span>
          </button>
          <button
            onClick={handleArchiveToggle}
            className="px-3 py-1.5 rounded-lg bg-card hover:bg-muted text-warning text-xs font-medium border border-border transition-colors flex items-center gap-1.5"
          >
            {task.is_archived ? <ArchiveRestore className="w-3.5 h-3.5" /> : <Archive className="w-3.5 h-3.5" />}
            <span>{task.is_archived ? 'Restore' : 'Archive'}</span>
          </button>
          <button
            onClick={handleDelete}
            disabled={isDeleting}
            className="px-3 py-1.5 rounded-lg bg-destructive/10 hover:bg-destructive/20 text-destructive text-xs font-medium border border-destructive/20 transition-colors flex items-center gap-1.5"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Delete</span>
          </button>
        </div>
      </div>

      {/* Main Task View */}
      <div className="space-y-6">
        <div className="bg-card border border-border rounded-2xl p-6 sm:p-8 shadow-sm">
          {/* Header Badges */}
          <div className="flex items-center gap-2 mb-4 flex-wrap">
            <TaskStatusBadge status={task.status} />
            <TaskPriorityBadge priority={task.priority} />
            {task.category && (
              <CategoryBadge category={task.category} size="md" />
            )}
            {task.is_overdue && (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-destructive/15 text-destructive border border-destructive/30">
                <AlertTriangle className="w-3 h-3" />
                Overdue
              </span>
            )}
            {task.is_archived && (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-muted text-muted-foreground border border-border">
                Archived
              </span>
            )}
          </div>

          {/* Title */}
          <h1 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight break-words">
            {task.title}
          </h1>

          {/* Tags */}
          {task.tags && task.tags.length > 0 && (
            <div className="mt-3 flex items-center gap-2 flex-wrap">
              {task.tags.map((tag) => (
                <TagBadge key={tag.id} tag={tag} size="md" />
              ))}
            </div>
          )}

          {/* Description */}
          <div className="mt-6 pt-6 border-t border-border">
            <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2">
              Description
            </h3>
            {task.description ? (
              <p className="text-sm text-foreground/90 leading-relaxed whitespace-pre-wrap break-words">
                {task.description}
              </p>
            ) : (
              <p className="text-xs text-muted-foreground italic">No description provided.</p>
            )}
          </div>

          {/* Scheduling & Lifecycle Meta */}
          <div className="mt-8 pt-6 border-t border-border grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 text-xs">
            <div className="p-3.5 rounded-xl bg-muted/40 border border-border">
              <span className="text-muted-foreground block mb-1">Start Date</span>
              <span className="text-foreground font-medium flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-muted-foreground" />
                {formatDate(task.start_date)}
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-muted/40 border border-border">
              <span className="text-muted-foreground block mb-1">Due Date</span>
              <span
                className={`font-medium flex items-center gap-1.5 ${
                  task.is_overdue ? 'text-destructive font-semibold' : 'text-foreground'
                }`}
              >
                <Clock className="w-3.5 h-3.5" />
                {formatDate(task.due_date)}
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-muted/40 border border-border">
              <span className="text-muted-foreground block mb-1">Completed At</span>
              <span className="text-foreground font-medium flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-success" />
                {formatDate(task.completed_at)}
              </span>
            </div>

            <div className="p-3.5 rounded-xl bg-muted/40 border border-border">
              <span className="text-muted-foreground block mb-1">Created At</span>
              <span className="text-foreground font-medium">{formatDate(task.created_at)}</span>
            </div>
          </div>
        </div>

        {/* Subtasks Section */}
        <div className="bg-card border border-border rounded-2xl p-6 sm:p-8 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-foreground tracking-tight">Subtasks</h2>
          </div>

          {/* Subtask Progress indicator */}
          {task.progress && task.progress.total_subtasks > 0 && (
            <div className="mb-4">
              <SubtaskProgress progress={task.progress} />
            </div>
          )}

          <SubtaskList
            parentTaskId={task.id}
            subtasks={task.subtasks || []}
            onCreateSubtask={handleCreateSubtask}
            onUpdateSubtask={handleUpdateSubtask}
            onDeleteSubtask={handleDeleteSubtask}
          />
        </div>

        {/* Activity Timeline Section */}
        <div className="bg-card border border-border rounded-2xl p-6 sm:p-8 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-foreground tracking-tight">Activity History</h2>
          </div>
          <ActivityTimeline taskId={task.id} />
        </div>
      </div>

      {/* Edit Modal */}
      <TaskFormModal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        onSubmit={handleUpdate}
        initialTask={task}
        categories={categories}
        tags={tags}
      />
    </div>
  );
};
