import React, { useState, useRef, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, Search, Plus, Bell, User as UserIcon, LogOut, Settings, ChevronDown } from 'lucide-react';
import { ThemeSwitcher } from '../ui/ThemeSwitcher';
import { getPageTitle } from './navigation';
import { useAuth } from '../../hooks/useAuth';
import { GlobalSearchModal } from './GlobalSearchModal';
import { TaskFormModal } from '../tasks/TaskForm';
import { tasksApi } from '../../api/tasks';
import { TaskCreatePayload } from '../../types/task';

interface TopBarProps {
  onOpenMobileMenu: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({ onOpenMobileMenu }) => {
  const { pathname } = useLocation();
  const { user, logout, logoutAll } = useAuth();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isQuickAddOpen, setIsQuickAddOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  const handleQuickAddSubmit = async (payload: TaskCreatePayload) => {
    await tasksApi.createTask(payload);
    setIsQuickAddOpen(false);
  };

  const pageTitle = getPageTitle(pathname);

  useEffect(() => {
    if (!isMenuOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setIsMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isMenuOpen]);

  return (
    <header className="h-14 border-b border-border bg-card/90 backdrop-blur-md sticky top-0 z-30 px-4 sm:px-6 flex items-center justify-between gap-3">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation"
          className="lg:hidden p-2 -ml-2 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted"
        >
          <Menu className="w-5 h-5" />
        </button>
        <h1 className="text-base sm:text-lg font-semibold text-foreground truncate">{pageTitle}</h1>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <button
          type="button"
          onClick={() => setIsSearchOpen(true)}
          aria-label="Search tasks"
          title="Search tasks"
          className="hidden sm:inline-flex items-center gap-2 h-8 px-3 rounded-lg border border-border bg-muted/60 text-xs text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
        >
          <Search className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Search...</span>
        </button>

        <button
          type="button"
          onClick={() => setIsQuickAddOpen(true)}
          aria-label="Quick add task"
          title="Quick add task"
          className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg bg-primary text-primary-foreground hover:bg-primary-hover text-xs font-medium transition-colors"
        >
          <Plus className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden sm:inline">Quick Add</span>
        </button>

        <Link
          to="/notifications"
          aria-label="Notifications"
          title="Notifications"
          className="p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
        >
          <Bell className="w-4 h-4" />
        </Link>

        <div className="hidden md:block">
          <ThemeSwitcher />
        </div>

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setIsMenuOpen((prev) => !prev)}
            aria-expanded={isMenuOpen}
            aria-haspopup="menu"
            aria-label="User menu"
            className="inline-flex items-center gap-2 h-8 px-2.5 rounded-lg border border-border bg-card hover:bg-muted text-xs font-medium text-foreground transition-colors"
          >
            <UserIcon className="w-3.5 h-3.5 text-primary" aria-hidden="true" />
            <span className="hidden sm:inline max-w-[120px] truncate">
              {user?.display_name || user?.email || 'Account'}
            </span>
            <ChevronDown className="w-3.5 h-3.5 text-muted-foreground" aria-hidden="true" />
          </button>

          {isMenuOpen && (
            <div
              role="menu"
              className="absolute right-0 mt-2 w-56 rounded-lg border border-border bg-popover text-popover-foreground shadow-lg py-1.5 z-50"
            >
              <div className="px-3 py-2 border-b border-border">
                <p className="text-xs font-semibold truncate">{user?.display_name || 'DayFlow User'}</p>
                {user?.email && <p className="text-[11px] text-muted-foreground truncate">{user.email}</p>}
              </div>

              <div className="md:hidden px-3 py-2 border-b border-border">
                <ThemeSwitcher className="w-full justify-between" />
              </div>

              <Link
                to="/settings/notifications"
                role="menuitem"
                onClick={() => setIsMenuOpen(false)}
                className="flex items-center gap-2 px-3 py-2 text-xs text-foreground hover:bg-muted transition-colors"
              >
                <Settings className="w-3.5 h-3.5 text-muted-foreground" />
                <span>Settings</span>
              </Link>

              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setIsMenuOpen(false);
                  logout();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 text-xs text-foreground hover:bg-muted transition-colors text-left"
              >
                <LogOut className="w-3.5 h-3.5 text-muted-foreground" />
                <span>Sign Out</span>
              </button>

              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setIsMenuOpen(false);
                  logoutAll();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 text-xs text-danger hover:bg-danger/10 transition-colors text-left"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Sign Out All Devices</span>
              </button>
            </div>
          )}
        </div>
      </div>

      <GlobalSearchModal isOpen={isSearchOpen} onClose={() => setIsSearchOpen(false)} />

      <TaskFormModal
        isOpen={isQuickAddOpen}
        onClose={() => setIsQuickAddOpen(false)}
        onSubmit={handleQuickAddSubmit}
        categories={[]}
        tags={[]}
      />
    </header>
  );
};
