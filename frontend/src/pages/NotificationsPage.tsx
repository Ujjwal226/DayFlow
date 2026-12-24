import React, { useState, useEffect } from 'react';
import { getNotifications, markNotificationAsRead, markAllNotificationsAsRead, deleteNotification } from '../api/notifications';
import { Notification } from '../types/notification';
import { NotificationItem } from '../components/notifications/NotificationItem';
import { NotificationBell } from '../components/notifications/NotificationBell';

export const NotificationsPage: React.FC = () => {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [unreadFilter, setUnreadFilter] = useState<string>('all');
  const [loading, setLoading] = useState<boolean>(true);

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const isRead = unreadFilter === 'unread' ? false : unreadFilter === 'read' ? true : undefined;
      const data = await getNotifications(isRead, 100, 0);
      setNotifications(data);
    } catch {
      // Failed to load
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unreadFilter]);

  const handleMarkAsRead = async (id: string) => {
    try {
      await markNotificationAsRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true, read_at: new Date().toISOString() } : n))
      );
    } catch {
      // Failed
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await markAllNotificationsAsRead();
      setNotifications((prev) =>
        prev.map((n) => ({ ...n, is_read: true, read_at: new Date().toISOString() }))
      );
    } catch {
      // Failed
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteNotification(id);
      setNotifications((prev) => prev.filter((n) => n.id !== id));
    } catch {
      // Failed
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6" data-testid="notifications-page">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-border">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight">Notifications</h1>
          <p className="text-sm text-muted-foreground mt-1">
            View your notification history, reminders, and alerts
          </p>
        </div>

        <div className="flex items-center gap-3">
          <NotificationBell />
          <button
            onClick={handleMarkAllRead}
            className="px-4 py-2 text-xs font-medium text-foreground bg-card border border-border rounded-lg hover:bg-muted shadow-sm transition-colors"
          >
            Mark all read
          </button>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button
          onClick={() => setUnreadFilter('all')}
          className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${
            unreadFilter === 'all'
              ? 'bg-primary text-primary-foreground'
              : 'bg-card text-muted-foreground border border-border hover:bg-muted hover:text-foreground'
          }`}
        >
          All
        </button>
        <button
          onClick={() => setUnreadFilter('unread')}
          className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${
            unreadFilter === 'unread'
              ? 'bg-primary text-primary-foreground'
              : 'bg-card text-muted-foreground border border-border hover:bg-muted hover:text-foreground'
          }`}
        >
          Unread
        </button>
        <button
          onClick={() => setUnreadFilter('read')}
          className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${
            unreadFilter === 'read'
              ? 'bg-primary text-primary-foreground'
              : 'bg-card text-muted-foreground border border-border hover:bg-muted hover:text-foreground'
          }`}
        >
          Read
        </button>
      </div>

      {loading ? (
        <div className="p-12 text-center text-muted-foreground text-sm">Loading notifications...</div>
      ) : notifications.length === 0 ? (
        <div className="p-12 text-center bg-card border border-border rounded-2xl shadow-sm">
          <p className="text-muted-foreground text-sm">No notifications found.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {notifications.map((item) => (
            <NotificationItem
              key={item.id}
              notification={item}
              onMarkAsRead={handleMarkAsRead}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}
    </div>
  );
};
