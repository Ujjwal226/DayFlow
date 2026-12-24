import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, X, CheckSquare, FolderKanban, FileText, Loader2 } from 'lucide-react';
import { tasksApi } from '../../api/tasks';
import { projectsApi } from '../../api/projects';
import { notesApi } from '../../api/notes';

interface GlobalSearchModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface SearchResultItem {
  id: string;
  type: 'task' | 'project' | 'note';
  title: string;
  subtitle?: string;
  path: string;
}

export const GlobalSearchModal: React.FC<GlobalSearchModalProps> = ({ isOpen, onClose }) => {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isOpen) {
      setQuery('');
      setResults([]);
      setError(null);
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen) return;
    const trimmed = query.trim();
    if (!trimmed) {
      setResults([]);
      setLoading(false);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    const timer = setTimeout(async () => {
      try {
        const [tasksRes, projectsRes, notesRes] = await Promise.all([
          tasksApi.listTasks({ search: trimmed, page_size: 5 }),
          projectsApi.list({ search: trimmed, page_size: 5 }),
          notesApi.listNotes({ search: trimmed, page_size: 5 }),
        ]);

        if (cancelled) return;

        const combined: SearchResultItem[] = [
          ...(tasksRes.items || []).map((t) => ({
            id: `task-${t.id}`,
            type: 'task' as const,
            title: t.title,
            subtitle: t.status,
            path: `/tasks/${t.id}`,
          })),
          ...(projectsRes.items || []).map((p) => ({
            id: `project-${p.id}`,
            type: 'project' as const,
            title: p.name,
            subtitle: p.status,
            path: `/projects/${p.id}`,
          })),
          ...(notesRes.items || []).map((n) => ({
            id: `note-${n.id}`,
            type: 'note' as const,
            title: n.title || 'Untitled Note',
            subtitle: 'Note',
            path: '/notes',
          })),
        ];

        setResults(combined);
      } catch {
        if (!cancelled) {
          setError('Failed to search workspace. Please try again.');
          setResults([]);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 250);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, isOpen]);

  if (!isOpen) return null;

  const handleSelect = (item: SearchResultItem) => {
    onClose();
    navigate(item.path);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && results.length > 0) {
      e.preventDefault();
      handleSelect(results[0]);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm flex items-start justify-center pt-20 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Global search"
    >
      <div className="bg-card border border-border rounded-2xl max-w-lg w-full shadow-2xl overflow-hidden">
        <div className="flex items-center gap-3 px-4 py-3 border-b border-border">
          <Search className="w-4 h-4 text-muted-foreground shrink-0" />
          <input
            ref={inputRef}
            type="text"
            aria-label="Search workspace"
            placeholder="Search tasks, projects, and notes..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            className="flex-1 bg-transparent text-sm text-foreground placeholder-muted-foreground focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close search"
            className="p-1 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto p-2">
          {loading ? (
            <div className="py-8 flex items-center justify-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="w-4 h-4 animate-spin text-primary" />
              <span>Searching...</span>
            </div>
          ) : error ? (
            <div className="py-6 text-center text-xs text-destructive">{error}</div>
          ) : !query.trim() ? (
            <div className="py-8 text-center text-xs text-muted-foreground">
              Type to search your tasks, projects, and notes.
            </div>
          ) : results.length === 0 ? (
            <div className="py-8 text-center text-xs text-muted-foreground">
              No matching results found.
            </div>
          ) : (
            <div className="space-y-1">
              {results.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleSelect(item)}
                  className="w-full flex items-center justify-between gap-3 px-3 py-2 rounded-lg text-left hover:bg-muted transition-colors"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    {item.type === 'task' && <CheckSquare className="w-4 h-4 text-primary shrink-0" />}
                    {item.type === 'project' && <FolderKanban className="w-4 h-4 text-primary shrink-0" />}
                    {item.type === 'note' && <FileText className="w-4 h-4 text-primary shrink-0" />}
                    <span className="text-sm font-medium text-foreground truncate">{item.title}</span>
                  </div>
                  <span className="text-[11px] text-muted-foreground uppercase shrink-0">
                    {item.subtitle || item.type}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
