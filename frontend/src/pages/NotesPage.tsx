import React, { useEffect, useState, useMemo, useCallback, useRef } from 'react';
import { notesApi } from '../api/notes';
import { projectsApi } from '../api/projects';
import { tasksApi } from '../api/tasks';
import { categoriesApi } from '../api/categories';
import { tagsApi } from '../api/tags';
import { Note } from '../types/note';
import { Project } from '../types/project';
import { Task } from '../types/task';
import { Category } from '../types/category';
import { Tag } from '../types/tag';
import { NoteSidebar } from '../components/notes/NoteSidebar';
import { NoteCard } from '../components/notes/NoteCard';
import { NoteEditor } from '../components/notes/NoteEditor';
import { NoteMetadataPanel } from '../components/notes/NoteMetadataPanel';
import { FileText, AlertCircle, Pin } from 'lucide-react';

export const NotesPage: React.FC = () => {

  // Data state
  const [notes, setNotes] = useState<Note[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [tags, setTags] = useState<Tag[]>([]);

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Active note selection and editing state
  const [selectedNoteId, setSelectedNoteId] = useState<string | null>(null);
  const [editorTitle, setEditorTitle] = useState('');
  const [editorContent, setEditorContent] = useState('');
  const [saveStatus, setSaveStatus] = useState<'saved' | 'saving' | 'unsaved' | 'error'>('saved');
  const [lastSavedAt, setLastSavedAt] = useState<Date | null>(null);

  // Filter state
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string | 'ALL'>('ALL');
  const [selectedTag, setSelectedTag] = useState<string | 'ALL'>('ALL');
  const [filterView, setFilterView] = useState<'active' | 'archived'>('active');

  // Debounce autosave timer ref
  const autosaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Fetch initial notes and reference records
  const loadInitialData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [notesRes, projectsRes, tasksRes, categoriesRes, tagsRes] = await Promise.all([
        notesApi.listNotes({ page: 1, page_size: 100, is_archived: filterView === 'archived' }),
        projectsApi.list({ page_size: 100 }),
        tasksApi.listTasks({ page_size: 100, is_archived: false }),
        categoriesApi.listCategories(),
        tagsApi.listTags(),
      ]);

      setNotes(notesRes.items);
      setProjects(projectsRes.items);
      setTasks(tasksRes.items);
      setCategories(categoriesRes);
      setTags(tagsRes);

      // Select first note if none selected
      if (notesRes.items.length > 0 && !selectedNoteId) {
        const first = notesRes.items[0];
        setSelectedNoteId(first.id);
        setEditorTitle(first.title);
        setEditorContent(first.content);
        setSaveStatus('saved');
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load notes workspace data.';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [filterView, selectedNoteId]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  // Find currently selected note object
  const selectedNote = useMemo(() => {
    return notes.find((n) => n.id === selectedNoteId) || null;
  }, [notes, selectedNoteId]);

  // Filter notes client-side based on sidebar controls
  const filteredNotes = useMemo(() => {
    return notes.filter((n) => {
      // Archive view filter
      if (filterView === 'archived') {
        if (!n.is_archived) return false;
      } else {
        if (n.is_archived) return false;
      }

      // Search
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesTitle = n.title.toLowerCase().includes(q);
        const matchesContent = n.content.toLowerCase().includes(q);
        if (!matchesTitle && !matchesContent) return false;
      }

      // Category
      if (selectedCategory !== 'ALL') {
        if (n.category_id !== selectedCategory) return false;
      }

      // Tag
      if (selectedTag !== 'ALL') {
        if (!n.tags || !n.tags.some((t) => t.id === selectedTag)) return false;
      }

      return true;
    });
  }, [notes, filterView, searchQuery, selectedCategory, selectedTag]);

  // Separate pinned vs regular
  const pinnedNotes = useMemo(() => {
    return filteredNotes.filter((n) => n.is_pinned);
  }, [filteredNotes]);

  const regularNotes = useMemo(() => {
    return filteredNotes.filter((n) => !n.is_pinned);
  }, [filteredNotes]);

  // Autosave executor
  const performSave = useCallback(
    async (noteId: string, title: string, content: string) => {
      setSaveStatus('saving');
      try {
        const updated = await notesApi.updateNote(noteId, {
          title: title.trim() || 'Untitled Note',
          content,
        });

        setNotes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
        setSaveStatus('saved');
        setLastSavedAt(new Date());
      } catch {
        setSaveStatus('error');
      }
    },
    []
  );

  // Trigger autosave when title or content changes
  const handleTitleChange = (newTitle: string) => {
    setEditorTitle(newTitle);
    setSaveStatus('unsaved');

    if (!selectedNoteId) return;

    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(() => {
      performSave(selectedNoteId, newTitle, editorContent);
    }, 1000);
  };

  const handleContentChange = (newContent: string) => {
    setEditorContent(newContent);
    setSaveStatus('unsaved');

    if (!selectedNoteId) return;

    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(() => {
      performSave(selectedNoteId, editorTitle, newContent);
    }, 1000);
  };

  // Immediate explicit save
  const handleSaveExplicit = () => {
    if (!selectedNoteId) return;
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    performSave(selectedNoteId, editorTitle, editorContent);
  };

  // Switch active note
  const handleSelectNote = (note: Note) => {
    // If unsaved changes on current, save before switching
    if (saveStatus === 'unsaved' && selectedNoteId) {
      performSave(selectedNoteId, editorTitle, editorContent);
    }
    setSelectedNoteId(note.id);
    setEditorTitle(note.title);
    setEditorContent(note.content);
    setSaveStatus('saved');
  };

  // Create new note
  const handleNewNote = async () => {
    try {
      const newNote = await notesApi.createNote({
        title: 'Untitled Note',
        content: '',
        is_pinned: false,
      });

      setNotes((prev) => [newNote, ...prev]);
      setSelectedNoteId(newNote.id);
      setEditorTitle(newNote.title);
      setEditorContent(newNote.content);
      setSaveStatus('saved');
    } catch {
      setError('Failed to create new note.');
    }
  };

  // Pin/unpin note
  const handleTogglePin = async (note: Note) => {
    try {
      const updated = await notesApi.updateNote(note.id, {
        is_pinned: !note.is_pinned,
      });
      setNotes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
    } catch {
      setError(`Failed to update pinned state for "${note.title}".`);
    }
  };

  // Archive/restore note
  const handleToggleArchive = async (note: Note) => {
    try {
      const updated = await notesApi.updateNote(note.id, {
        is_archived: !note.is_archived,
      });
      setNotes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
    } catch {
      setError(`Failed to update archive status for "${note.title}".`);
    }
  };

  // Delete note
  const handleDeleteNote = async (note: Note) => {
    if (!window.confirm(`Are you sure you want to delete note "${note.title}"?`)) return;

    try {
      await notesApi.deleteNote(note.id);
      setNotes((prev) => prev.filter((n) => n.id !== note.id));
      if (selectedNoteId === note.id) {
        setSelectedNoteId(null);
        setEditorTitle('');
        setEditorContent('');
      }
    } catch {
      setError(`Failed to delete note "${note.title}".`);
    }
  };

  // Update metadata (associations)
  const handleUpdateMetadata = async (updates: {
    category_id?: string | null;
    project_id?: string | null;
    task_id?: string | null;
    tag_ids?: string[];
  }) => {
    if (!selectedNoteId) return;

    try {
      const updated = await notesApi.updateNote(selectedNoteId, updates);
      setNotes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
    } catch {
      setError('Failed to update note associations.');
    }
  };

  return (
    <div className="flex flex-col md:flex-row gap-6">
      {/* Error notification */}
      {error && (
        <div className="md:hidden mb-4 p-3 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="font-semibold">
            Dismiss
          </button>
        </div>
      )}

      {/* Left Column: Sidebar & Note List */}
      <div className="w-full md:w-80 lg:w-96 flex flex-col gap-4 shrink-0">
        <NoteSidebar
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          selectedCategory={selectedCategory}
          onCategoryChange={setSelectedCategory}
          selectedTag={selectedTag}
          onTagChange={setSelectedTag}
          filterView={filterView}
          onFilterViewChange={setFilterView}
          categories={categories}
          tags={tags}
          onNewNote={handleNewNote}
        />

        {/* Notes list */}
        <div className="space-y-4 overflow-y-auto max-h-[calc(100vh-280px)] pr-1">
          {/* Pinned section */}
          {pinnedNotes.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-bold text-warning px-1">
                <Pin className="w-3 h-3" />
                <span>Pinned ({pinnedNotes.length})</span>
              </div>
              {pinnedNotes.map((note) => (
                <NoteCard
                  key={note.id}
                  note={note}
                  isSelected={selectedNoteId === note.id}
                  onSelect={handleSelectNote}
                  onTogglePin={handleTogglePin}
                  onToggleArchive={handleToggleArchive}
                  onDelete={handleDeleteNote}
                />
              ))}
            </div>
          )}

          {/* Regular section */}
          <div className="space-y-2">
            {pinnedNotes.length > 0 && regularNotes.length > 0 && (
              <div className="text-xs font-semibold text-muted-foreground px-1">Other Notes</div>
            )}
              {regularNotes.map((note) => (
                <NoteCard
                  key={note.id}
                  note={note}
                  isSelected={selectedNoteId === note.id}
                  onSelect={handleSelectNote}
                  onTogglePin={handleTogglePin}
                  onToggleArchive={handleToggleArchive}
                  onDelete={handleDeleteNote}
                />
              ))}
            </div>

          {/* Empty state */}
          {filteredNotes.length === 0 && !isLoading && (
            <div className="p-8 text-center rounded-2xl border-2 border-dashed border-border text-muted-foreground text-xs">
              <FileText className="w-8 h-8 mx-auto mb-2 opacity-60" />
              <p className="font-semibold text-foreground">No notes found</p>
              <p className="text-[11px] mt-0.5">Create a note or adjust your filters</p>
            </div>
          )}
        </div>
      </div>

      {/* Center & Right Column: Editor & Association Details */}
      <div className="flex-1 flex flex-col lg:flex-row gap-6 min-w-0">
        {selectedNoteId ? (
          <>
            {/* Note Editor */}
            <div className="flex-1 min-w-0 min-h-[500px]">
              <NoteEditor
                title={editorTitle}
                content={editorContent}
                onTitleChange={handleTitleChange}
                onContentChange={handleContentChange}
                saveStatus={saveStatus}
                lastSavedAt={lastSavedAt}
                onSaveExplicit={handleSaveExplicit}
              />
            </div>

            {/* Note Metadata & Associations Panel */}
            {selectedNote && (
              <div className="w-full lg:w-72 shrink-0">
                <NoteMetadataPanel
                  note={selectedNote}
                  projects={projects}
                  tasks={tasks}
                  categories={categories}
                  allTags={tags}
                  onUpdateMetadata={handleUpdateMetadata}
                />
              </div>
            )}
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center p-12 text-center rounded-2xl bg-card border border-border text-muted-foreground">
            <FileText className="w-12 h-12 opacity-50 mb-3" />
            <h3 className="text-base font-semibold text-foreground">No note selected</h3>
            <p className="text-xs text-muted-foreground mt-1">
              Select a note from the left sidebar or create a new note to start writing.
            </p>
            <button
              onClick={handleNewNote}
              className="mt-4 px-4 py-2 bg-primary hover:bg-primary-hover text-primary-foreground font-semibold rounded-xl text-xs transition-colors"
            >
              Create New Note
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
