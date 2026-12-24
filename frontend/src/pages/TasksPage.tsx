import React, { useState } from 'react';
import { useTasks } from '../hooks/useTasks';
import { Task, TaskCreatePayload } from '../types/task';
import { TaskStatisticsCard } from '../components/tasks/TaskStatistics';
import { TaskSearch } from '../components/tasks/TaskSearch';
import { TaskFilters } from '../components/tasks/TaskFilters';
import { TaskList } from '../components/tasks/TaskList';
import { TaskFormModal } from '../components/tasks/TaskForm';
import { CategoryManager } from '../components/categories/CategoryManager';
import { TagManager } from '../components/tags/TagManager';
import {
  Plus,
  ChevronLeft,
  ChevronRight,
  AlertCircle,
  FolderPlus,
  Tag,
} from 'lucide-react';

export const TasksPage: React.FC = () => {
  const {
    tasks,
    total,
    totalPages,
    statistics,
    categories,
    tags,
    filters,
    setFilters,
    isLoading,
    error,
    createTask,
    updateTask,
    deleteTask,
    duplicateTask,
    archiveTask,
    restoreTask,
    createCategory,
    deleteCategory,
    createTag,
    deleteTag,
  } = useTasks();

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);
  const [isCategoryModalOpen, setIsCategoryModalOpen] = useState(false);
  const [isTagModalOpen, setIsTagModalOpen] = useState(false);

  const handleCreateOpen = () => {
    setEditingTask(null);
    setIsModalOpen(true);
  };

  const handleEditOpen = (task: Task) => {
    setEditingTask(task);
    setIsModalOpen(true);
  };

  const handleFormSubmit = async (payload: TaskCreatePayload) => {
    if (editingTask) {
      await updateTask(editingTask.id, payload);
    } else {
      await createTask(payload);
    }
  };

  const handleArchiveToggle = async (taskId: string, isArchived: boolean) => {
    if (isArchived) {
      await restoreTask(taskId);
    } else {
      await archiveTask(taskId);
    }
  };

  const handleDeleteConfirm = async () => {
    if (deleteConfirmId) {
      await deleteTask(deleteConfirmId);
      setDeleteConfirmId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight flex items-center gap-2.5">
            <span>Task Management</span>
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-muted text-muted-foreground font-medium border border-border">
              {total} tasks
            </span>
          </h1>
          <p className="text-muted-foreground text-sm mt-1">
            Organize, track, and accomplish your personal priorities.
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            onClick={() => setIsCategoryModalOpen(true)}
            className="px-3 py-2 rounded-lg bg-card border border-border hover:bg-muted text-foreground text-xs font-medium transition-colors flex items-center gap-1.5"
          >
            <FolderPlus className="w-3.5 h-3.5 text-primary" />
            <span>Categories</span>
          </button>

          <button
            onClick={() => setIsTagModalOpen(true)}
            className="px-3 py-2 rounded-lg bg-card border border-border hover:bg-muted text-foreground text-xs font-medium transition-colors flex items-center gap-1.5"
          >
            <Tag className="w-3.5 h-3.5 text-primary" />
            <span>Tags</span>
          </button>

          <button
            onClick={handleCreateOpen}
            className="px-4 py-2 rounded-lg bg-primary hover:bg-primary-hover text-primary-foreground font-medium text-xs transition-colors shadow-sm flex items-center justify-center gap-1.5 shrink-0"
          >
            <Plus className="w-4 h-4" />
            <span>Create Task</span>
          </button>
        </div>
      </div>

      {/* Global Error Banner */}
      {error && (
        <div className="p-4 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

        {/* Aggregate Statistics */}
        <TaskStatisticsCard stats={statistics} isLoading={isLoading && !statistics} />

        {/* Search & Filter Bar */}
        <div className="space-y-3 mb-6">
          <div className="flex flex-col sm:flex-row gap-3">
            <TaskSearch
              value={filters.search || ''}
              onChange={(val) => setFilters({ ...filters, search: val, page: 1 })}
            />
          </div>

          <TaskFilters
            filters={filters}
            categories={categories}
            tags={tags}
            onChange={(newFilters) => setFilters(newFilters)}
            onReset={() =>
              setFilters({
                page: 1,
                page_size: 20,
                is_archived: false,
                sort_by: 'created_at',
                sort_order: 'desc',
              })
            }
          />
        </div>

        {/* Task List Component */}
        <TaskList
          tasks={tasks}
          isLoading={isLoading}
          onEdit={handleEditOpen}
          onDuplicate={duplicateTask}
          onArchiveToggle={handleArchiveToggle}
          onDelete={(id) => setDeleteConfirmId(id)}
          onCreateClick={handleCreateOpen}
        />

        {/* Pagination Controls */}
        {totalPages > 1 && (
          <div className="pt-4 flex items-center justify-between border-t border-border text-xs text-muted-foreground">
            <div>
              Showing page {filters.page || 1} of {totalPages} ({total} items total)
            </div>
            <div className="flex items-center gap-2">
              <button
                disabled={(filters.page || 1) <= 1}
                onClick={() =>
                  setFilters({ ...filters, page: Math.max(1, (filters.page || 1) - 1) })
                }
                className="px-3 py-1.5 rounded-lg bg-card border border-border hover:bg-muted disabled:opacity-40 disabled:pointer-events-none transition-colors flex items-center gap-1"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span>Previous</span>
              </button>
              <button
                disabled={(filters.page || 1) >= totalPages}
                onClick={() =>
                  setFilters({ ...filters, page: (filters.page || 1) + 1 })
                }
                className="px-3 py-1.5 rounded-lg bg-card border border-border hover:bg-muted disabled:opacity-40 disabled:pointer-events-none transition-colors flex items-center gap-1"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}

      {/* Task Creation / Editing Modal */}
      <TaskFormModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSubmit={handleFormSubmit}
        initialTask={editingTask}
        categories={categories}
        tags={tags}
      />

      {/* Category Manager Modal */}
      <CategoryManager
        isOpen={isCategoryModalOpen}
        onClose={() => setIsCategoryModalOpen(false)}
        categories={categories}
        onCreateCategory={async (payload) => {
          await createCategory(payload);
        }}
        onDeleteCategory={deleteCategory}
      />

      {/* Tag Manager Modal */}
      <TagManager
        isOpen={isTagModalOpen}
        onClose={() => setIsTagModalOpen(false)}
        tags={tags}
        onCreateTag={async (payload) => {
          await createTag(payload);
        }}
        onDeleteTag={deleteTag}
      />

      {/* Delete Confirmation Dialog */}
      {deleteConfirmId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-background/80 backdrop-blur-sm animate-fade-in">
          <div className="w-full max-w-sm bg-card border border-border rounded-2xl p-6 text-foreground shadow-xl">
            <h3 className="text-base font-semibold text-foreground">Delete Task?</h3>
            <p className="text-xs text-muted-foreground mt-2">
              Are you sure you want to delete this task? This action cannot be undone.
            </p>
            <div className="mt-5 flex items-center justify-end gap-3">
              <button
                onClick={() => setDeleteConfirmId(null)}
                className="px-3.5 py-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted text-xs font-medium transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleDeleteConfirm}
                className="px-4 py-1.5 rounded-lg bg-destructive hover:bg-destructive/90 text-destructive-foreground text-xs font-semibold transition-colors shadow-sm"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
