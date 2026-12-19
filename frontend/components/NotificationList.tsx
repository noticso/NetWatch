import { CircleCheck, ExternalLink, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router';
import type { AppNotification } from '../types/notification';
import Button from './ui/Button';
import { formatDateTime, formatRelative } from '../utils/format';

interface NotificationListProps {
  items: AppNotification[];
  pendingId: number | 'all' | null;
  onMarkRead: (id: number) => void;
}

export default function NotificationList({ items, pendingId, onMarkRead }: NotificationListProps) {
  return <ul className="divide-y divide-border">{items.map((item) => {
    const resolved = item.event_type === 'RESOLVE';
    const unread = item.read_at === null;
    const Icon = resolved ? CircleCheck : ShieldAlert;
    return <li key={item.id} className={`border-l-2 px-4 py-4 ${unread ? 'border-l-primary bg-primary/5' : 'border-l-transparent'}`}>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className={`inline-flex items-center gap-2 font-medium ${resolved ? 'text-success' : 'text-warning'}`}><Icon size={16} aria-hidden="true" />{resolved ? 'Alert resolved' : 'Alert triggered'}</span>
        <span className={unread ? 'font-medium text-primary' : 'text-muted'}>{unread ? 'Unread' : `Read ${formatRelative(item.read_at ?? item.created_at)}`}</span>
      </div>
      <p className={`mt-2 text-sm leading-6 break-words [overflow-wrap:anywhere] ${unread ? 'text-foreground' : 'text-muted'}`}>{item.message}</p>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
        <time dateTime={item.created_at} title={formatDateTime(item.created_at)}>{formatDateTime(item.created_at)}</time>
        <Link to={`/alerts/${item.alert_id}`} className="inline-flex items-center gap-1 text-primary hover:underline">
          Alert #{item.alert_id}<ExternalLink size={12} aria-hidden="true" />
        </Link>
        <Link to={`/hosts/${item.ip_address}`} className="inline-flex items-center gap-1 font-mono text-primary hover:underline">
          {item.ip_address}<ExternalLink size={12} aria-hidden="true" />
        </Link>
        {unread && <Button className="min-h-9 text-xs" loading={pendingId === item.id} disabled={pendingId !== null}
          aria-label={`Mark notification ${item.id} as read`} onClick={() => onMarkRead(item.id)}>Mark as read</Button>}
      </div>
    </li>;
  })}</ul>;
}
