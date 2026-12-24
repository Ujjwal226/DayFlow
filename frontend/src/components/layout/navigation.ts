import React from 'react';
import {
  LayoutDashboard,
  CheckSquare,
  FolderKanban,
  Calendar,
  Columns3,
  Repeat,
  Target,
  FileText,
  BellRing,
  Timer,
  History,
  BarChart3,
  Wallet,
  Plug,
  Workflow,
  Sparkles,
  Bell,
  Settings,
} from 'lucide-react';

export interface NavItem {
  label: string;
  to: string;
  icon: React.FC<{ className?: string }>;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    title: 'Overview',
    items: [{ label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard }],
  },
  {
    title: 'Productivity',
    items: [
      { label: 'Tasks', to: '/tasks', icon: CheckSquare },
      { label: 'Projects', to: '/projects', icon: FolderKanban },
      { label: 'Calendar', to: '/calendar', icon: Calendar },
      { label: 'Kanban', to: '/kanban', icon: Columns3 },
      { label: 'Recurring Tasks', to: '/recurring-tasks', icon: Repeat },
      { label: 'Goals', to: '/goals', icon: Target },
      { label: 'Notes', to: '/notes', icon: FileText },
      { label: 'Reminders', to: '/reminders', icon: BellRing },
      { label: 'Focus', to: '/focus', icon: Timer },
      { label: 'Activity', to: '/activity', icon: History },
      { label: 'Analytics', to: '/analytics', icon: BarChart3 },
    ],
  },
  {
    title: 'Finance',
    items: [{ label: 'Finance', to: '/finance', icon: Wallet }],
  },
  {
    title: 'Intelligence',
    items: [
      { label: 'Integrations', to: '/settings/integrations', icon: Plug },
      { label: 'Automations', to: '/automations', icon: Workflow },
      { label: 'Insights', to: '/insights', icon: Sparkles },
    ],
  },
  {
    title: 'Settings',
    items: [
      { label: 'Notifications', to: '/notifications', icon: Bell },
      { label: 'Settings', to: '/settings/notifications', icon: Settings },
    ],
  },
];

export function getPageTitle(pathname: string): string {
  for (const group of NAV_GROUPS) {
    for (const item of group.items) {
      if (pathname === item.to || pathname.startsWith(`${item.to}/`)) {
        return item.label;
      }
    }
  }
  return 'DayFlow';
}
