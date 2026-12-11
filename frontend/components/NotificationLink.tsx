import { Bell } from 'lucide-react';
import { Link } from 'react-router';
import type { UnreadState } from '../hooks/useUnreadNotifications';

export default function NotificationLink({ unread }: { unread: UnreadState }) {
  const label = unread.status === 'success'
    ? `Notifications: ${unread.count} unread`
    : unread.status === 'loading' ? 'Notifications: loading unread count' : 'Notifications: unread count unavailable';
  const badge = unread.status === 'success' ? (unread.count > 99 ? '99+' : String(unread.count))
    : unread.status === 'loading' ? '…' : '?';
  const hasUnread = unread.status === 'success' && unread.count > 0;

  return (
    <Link to="/notifications" aria-label={label} title={label}
      className="relative flex min-h-11 items-center justify-center gap-2 rounded-md border border-border px-3 text-muted hover:text-foreground">
      <Bell size={19} aria-hidden="true" />
      <span aria-hidden="true" className={`min-w-5 rounded px-1 text-center text-xs font-semibold ${hasUnread ? 'bg-primary/15 text-primary' : 'text-muted'}`}>
        {badge}
      </span>
      <span className="sr-only" role="status">{label}</span>
    </Link>
  );
}
