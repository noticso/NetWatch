import { useRef, useState } from 'react';
import { Bell, RefreshCw } from 'lucide-react';
import NotificationList from '../components/NotificationList';
import useDashboardNotifications from '../hooks/useDashboardNotifications';
import useNotifications from '../hooks/useNotifications';

export default function NotificationsPage() {
  const { unread, revision, refresh, actions } = useDashboardNotifications();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [limit, setLimit] = useState(100);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const { state, reload } = useNotifications({ revision, limit, unreadOnly });
  const { pendingId, feedback, markRead, markAllRead } = actions;
  const hasUnread = unread.status === 'success' && unread.count > 0;

  return <>
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 ref={headingRef} tabIndex={-1} className="text-3xl font-semibold tracking-tight outline-none">Notifications</h1>
        <p className="mt-2 text-sm text-muted">Alert activity, newest first. Times are shown in your local timezone.</p>
      </div>
      <button type="button" disabled={state.status === 'loading'} onClick={() => { reload(); refresh(); }}
        className="inline-flex min-h-11 items-center gap-2 rounded-md border border-border bg-surface px-4 text-sm hover:border-primary disabled:opacity-50">
        <RefreshCw size={16} aria-hidden="true" />Refresh
      </button>
    </div>
    <div className="mt-6 flex flex-wrap items-end justify-between gap-4 rounded-lg border border-border bg-surface p-4">
      <div className="flex flex-wrap gap-4">
        <label className="flex flex-col gap-2 text-sm">Show
          <select value={unreadOnly ? 'unread' : 'all'} onChange={(event) => setUnreadOnly(event.target.value === 'unread')}
            className="min-h-11 rounded-md border border-border bg-background px-3 text-foreground">
            <option value="all">All notifications</option><option value="unread">Unread only</option>
          </select>
        </label>
        <label className="flex flex-col gap-2 text-sm">Recent results
          <select value={limit} onChange={(event) => setLimit(Number(event.target.value))}
            className="min-h-11 rounded-md border border-border bg-background px-3 text-foreground">
            <option value={25}>25</option><option value={100}>100</option><option value={500}>500</option>
          </select>
        </label>
      </div>
      <div>
        <button type="button" disabled={!hasUnread || pendingId !== null}
          onClick={() => { headingRef.current?.focus(); void markAllRead(); }}
          className="min-h-11 rounded-md border border-border px-4 text-sm font-medium text-primary hover:bg-primary/10 disabled:cursor-not-allowed disabled:opacity-50">
          {pendingId === 'all' ? 'Saving…' : 'Mark all as read'}
        </button>
        <p className="mt-2 max-w-xs text-xs text-muted">Applies to all unread notifications, including those outside this view.</p>
      </div>
    </div>
    {feedback && <p role={feedback.error ? 'alert' : 'status'} className={`mt-4 rounded-md border border-border p-3 text-sm ${feedback.error ? 'text-warning' : 'text-muted'}`}>{feedback.message}</p>}
    <div className="mt-6" aria-busy={state.status === 'loading'}>
      {state.status === 'loading' && <p role="status" className="rounded-lg border border-border bg-surface p-6 text-muted">Loading notifications…</p>}
      {state.status === 'error' && <div role="alert" className="rounded-lg border border-border bg-surface p-6">
        <p>Unable to load notifications.</p>
        <button type="button" onClick={reload} className="mt-3 min-h-11 rounded-md border border-border px-4 text-primary">Retry</button>
      </div>}
      {state.status === 'success' && <>
        <p role="status" className="mb-3 text-sm text-muted">Showing {state.items.length} {unreadOnly ? 'unread ' : ''}{state.items.length === 1 ? 'notification' : 'notifications'} · up to {limit} most recent.</p>
        {state.items.length === limit && <p className="mb-3 text-sm text-muted">More notifications may exist. {limit < 500 ? 'Increase the result limit to see more.' : 'This view is limited to the latest 500 results.'}</p>}
        <div className="overflow-hidden rounded-lg border border-border bg-surface">
          {state.items.length === 0 ? <div className="p-6"><Bell size={24} aria-hidden="true" className="mb-3 text-muted" />
            <h2 className="font-medium">{unreadOnly ? 'No unread notifications' : 'No notifications yet'}</h2>
            <p className="mt-2 text-sm text-muted">{unreadOnly ? 'You are all caught up.' : 'New alert activity will appear here.'}</p>
          </div> : <NotificationList items={state.items} pendingId={pendingId} onMarkRead={(id) => {
            headingRef.current?.focus(); void markRead(id);
          }} />}
        </div>
      </>}
    </div>
  </>;
}
