import { useEffect, useId, useRef, useState } from 'react';
import { Bell, X } from 'lucide-react';
import { Link } from 'react-router';
import type { UnreadState } from '../hooks/useUnreadNotifications';
import useNotifications from '../hooks/useNotifications';
import type { NotificationActions } from '../hooks/useNotificationActions';
import NotificationList from './NotificationList';

export default function NotificationMenu({ unread, revision, actions }: { unread: UnreadState; revision: number; actions: NotificationActions }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const panelId = useId();
  const titleId = useId();
  const { state, reload } = useNotifications({ enabled: open, revision, limit: 5 });
  const { pendingId, feedback, markRead, markAllRead } = actions;
  const label = unread.status === 'success' ? `Notifications: ${unread.count} unread`
    : unread.status === 'loading' ? 'Notifications: loading unread count' : 'Notifications: unread count unavailable';
  const badge = unread.status === 'success' ? (unread.count > 99 ? '99+' : String(unread.count))
    : unread.status === 'loading' ? '…' : '?';
  const hasUnread = unread.status === 'success' && unread.count > 0;

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (event.target instanceof Node && !rootRef.current?.contains(event.target)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault();
        setOpen(false);
        buttonRef.current?.focus();
      }
    }
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  function close() {
    setOpen(false);
    buttonRef.current?.focus();
  }

  return (
    <div ref={rootRef} className="relative" onBlur={(event) => {
      if (event.relatedTarget instanceof Node && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }}>
      <button ref={buttonRef} type="button" aria-label={label} title={label}
        aria-expanded={open} aria-controls={open ? panelId : undefined}
        onClick={() => { if (!open) reload(); setOpen(!open); }}
        className="flex min-h-11 items-center justify-center gap-2 rounded-md border border-border px-3 text-muted hover:text-foreground">
        <Bell size={19} aria-hidden="true" />
        <span aria-hidden="true" className={`min-w-5 rounded px-1 text-center text-xs font-semibold ${hasUnread ? 'bg-primary/15 text-primary' : 'text-muted'}`}>{badge}</span>
        <span className="sr-only" role="status">{label}</span>
      </button>
      {open && (
        <section id={panelId} aria-labelledby={titleId}
          className="fixed inset-x-4 top-20 z-40 overflow-hidden rounded-lg border border-border bg-surface shadow-xl sm:absolute sm:inset-x-auto sm:top-full sm:right-0 sm:mt-3 sm:w-96">
          <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
            <div>
              <h2 ref={headingRef} id={titleId} tabIndex={-1} className="font-semibold outline-none">Notifications</h2>
              <p className="mt-1 text-xs text-muted">Latest 5 · times shown in your local timezone</p>
            </div>
            <button type="button" onClick={close} aria-label="Close notifications" className="flex size-11 shrink-0 items-center justify-center rounded-md text-muted hover:bg-background hover:text-foreground"><X size={18} aria-hidden="true" /></button>
          </div>
          <div className="border-b border-border px-4 py-2">
            <button type="button" disabled={!hasUnread || pendingId !== null}
              onClick={() => { headingRef.current?.focus(); void markAllRead(); }}
              className="min-h-11 rounded px-2 text-sm font-medium text-primary hover:bg-primary/10 disabled:cursor-not-allowed disabled:opacity-50">
              {pendingId === 'all' ? 'Saving…' : 'Mark all as read'}
            </button>
            <p className="mb-1 text-xs text-muted">Applies to all unread notifications, including those not shown.</p>
          </div>
          <div className="max-h-[min(28rem,calc(100dvh-22rem))] overflow-y-auto overscroll-contain">
            {feedback && <p role={feedback.error ? 'alert' : 'status'} className={`border-b border-border px-4 py-3 text-xs ${feedback.error ? 'text-warning' : 'text-muted'}`}>{feedback.message}</p>}
            {state.status === 'loading' && <p role="status" className="p-5 text-sm text-muted">Loading notifications…</p>}
            {state.status === 'error' && <div role="alert" className="p-5 text-sm">
              <p>Unable to load notifications.</p>
              <button type="button" onClick={reload} className="mt-3 min-h-11 rounded-md border border-border px-4 text-primary">Retry</button>
            </div>}
            {state.status === 'success' && (state.items.length === 0
              ? <p role="status" className="p-5 text-sm text-muted">No notifications yet.</p>
              : <NotificationList items={state.items} pendingId={pendingId} onMarkRead={(id) => {
                // Keep focus inside the panel when the completed action disappears.
                headingRef.current?.focus();
                void markRead(id);
              }} />)}
          </div>
          <Link to="/notifications" onClick={() => setOpen(false)} className="flex min-h-11 items-center justify-center border-t border-border px-4 py-3 text-sm font-medium text-primary hover:bg-background">View all notifications</Link>
        </section>
      )}
    </div>
  );
}
