import { CircleCheck, ShieldAlert } from 'lucide-react';
import type { AppNotification } from '../types/notification';

const dateFormat = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' });

interface NotificationListProps {
  items: AppNotification[];
  pendingId: number | 'all' | null;
  onMarkRead: (id: number) => void;
}

export default function NotificationList({ items, pendingId, onMarkRead }: NotificationListProps) {
  return <ul className="divide-y divide-border">{items.map((item) => {
    const resolved = item.event_type === 'RESOLVE';
    const Icon = resolved ? CircleCheck : ShieldAlert;
    return <li key={item.id} className="px-4 py-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className={`inline-flex items-center gap-2 font-medium ${resolved ? 'text-success' : 'text-warning'}`}><Icon size={16} aria-hidden="true" />{resolved ? 'Alert resolved' : 'Alert triggered'}</span>
        <span className={item.read_at === null ? 'font-medium text-primary' : 'text-muted'}>{item.read_at === null ? 'Unread' : 'Read'}</span>
      </div>
      <p className="mt-2 text-sm leading-6 break-words [overflow-wrap:anywhere]">{item.message}</p>
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
        <span>Alert #{item.alert_id}</span>
        <time dateTime={item.created_at} title={item.created_at}>{dateFormat.format(new Date(item.created_at))}</time>
      </div>
      {item.read_at === null && <button type="button" disabled={pendingId !== null}
        aria-label={`Mark notification ${item.id} as read`}
        onClick={() => onMarkRead(item.id)}
        className="mt-3 min-h-11 rounded-md border border-border px-3 text-xs font-medium text-primary hover:bg-primary/10 disabled:cursor-wait disabled:opacity-50">
        {pendingId === item.id ? 'Saving…' : 'Mark as read'}
      </button>}
    </li>;
  })}</ul>;
}
