import { Menu, Settings, X } from 'lucide-react';
import { Link } from 'react-router';
import ApiHealthIndicator from './ApiHealthIndicator';
import type { ApiHealthStatus } from '../hooks/useApiHealth';
import LiveIndicator from './LiveIndicator';
import type { LiveStatus } from '../api/liveConnection';
import NotificationMenu from './NotificationMenu';
import type { UnreadState } from '../hooks/useUnreadNotifications';
import type { NotificationActions } from '../hooks/useNotificationActions';

interface TopbarProps {
  apiHealth: ApiHealthStatus;
  liveStatus: LiveStatus;
  unread: UnreadState;
  notificationRevision: number;
  notificationActions: NotificationActions;
  menuOpen: boolean;
  onToggleMenu: () => void;
}

export default function Topbar({ apiHealth, liveStatus, unread, notificationRevision, notificationActions, menuOpen, onToggleMenu }: TopbarProps) {
  return (
    <header className="border-b border-border bg-surface px-4 py-4 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button type="button" onClick={onToggleMenu} aria-expanded={menuOpen} aria-controls="sidebar"
            aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
            className="flex size-11 items-center justify-center rounded-md border border-border hover:bg-background lg:hidden">
            {menuOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          </button>
          <Link to="/" aria-label="NetWatch overview" className="text-xl font-semibold tracking-tight">
            Net<span className="text-primary">Watch</span>
          </Link>
        </div>
        <div className="flex items-center gap-2">
          <NotificationMenu unread={unread} revision={notificationRevision} actions={notificationActions} />
          <Link to="/settings" aria-label="Settings" title="Settings" className="flex size-11 items-center justify-center rounded-md border border-border text-muted hover:text-foreground">
            <Settings size={19} aria-hidden="true" />
          </Link>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-xs text-muted">
        <ApiHealthIndicator status={apiHealth} />
        <LiveIndicator status={liveStatus} />
      </div>
    </header>
  );
}
