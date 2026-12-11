import { useEffect, useId, useRef, useState } from 'react';
import { Bell, CircleCheck, ShieldAlert, X } from 'lucide-react';
import type { UnreadState } from '../hooks/useUnreadNotifications';
import useNotificationPreview from '../hooks/useNotificationPreview';

const dateFormat = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium', timeStyle: 'short',
});

export default function NotificationMenu({ unread, revision }: { unread: UnreadState; revision: number }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelId = useId();
  const titleId = useId();
  const { state, reload } = useNotificationPreview(open, revision);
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
              <h2 id={titleId} className="font-semibold">Notifications</h2>
              <p className="mt-1 text-xs text-muted">Latest 5 · times shown in your local timezone</p>
            </div>
            <button type="button" onClick={close} aria-label="Close notifications" className="flex size-11 shrink-0 items-center justify-center rounded-md text-muted hover:bg-background hover:text-foreground"><X size={18} aria-hidden="true" /></button>
          </div>
          <div className="max-h-[min(28rem,calc(100dvh-12rem))] overflow-y-auto overscroll-contain">
            {state.status === 'loading' && <p role="status" className="p-5 text-sm text-muted">Loading notifications…</p>}
            {state.status === 'error' && <div role="alert" className="p-5 text-sm">
              <p>Unable to load notifications.</p>
              <button type="button" onClick={reload} className="mt-3 min-h-11 rounded-md border border-border px-4 text-primary">Retry</button>
            </div>}
            {state.status === 'success' && (state.items.length === 0
              ? <p role="status" className="p-5 text-sm text-muted">No notifications yet.</p>
              : <ul className="divide-y divide-border">{state.items.map((item) => {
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
                </li>;
              })}</ul>)}
          </div>
        </section>
      )}
    </div>
  );
}
