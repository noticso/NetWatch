import { useEffect, useRef, useState } from 'react';
import { Outlet, useLocation } from 'react-router';
import Sidebar from '../components/Sidebar';
import Topbar from '../components/Topbar';
import { navigationItems } from '../navigation';
import useApiHealth from '../hooks/useApiHealth';
import useLiveConnection from '../hooks/useLiveConnection';
import useUnreadNotifications from '../hooks/useUnreadNotifications';
import useNotificationActions from '../hooks/useNotificationActions';
import type { DashboardNotifications } from '../hooks/useDashboardNotifications';

export default function DashboardLayout() {
  const { status: liveStatus, notificationRevision, refreshNotifications, live } = useLiveConnection();
  const apiHealth = useApiHealth(live.connection);
  const unread = useUnreadNotifications(notificationRevision);
  const actions = useNotificationActions(refreshNotifications);
  const [menuOpen, setMenuOpen] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const { pathname } = useLocation();

  useEffect(() => {
    const page = navigationItems.find(({ path }) => path === pathname || (path !== '/' && pathname.startsWith(`${path}/`)));
    document.title = `${page?.label ?? 'Page not found'} | NetWatch`;
    mainRef.current?.focus();
  }, [pathname]);

  return (
    <div className="min-h-dvh bg-background text-foreground">
      <a href="#main-content" className="sr-only z-50 rounded-md bg-primary p-3 font-medium text-background focus:not-sr-only focus:fixed focus:top-2 focus:left-2">Skip to content</a>
      <div className="flex flex-col lg:flex-row">
        <div className="lg:hidden">
          <Topbar apiHealth={apiHealth} liveStatus={liveStatus} unread={unread} notificationRevision={notificationRevision} notificationActions={actions} menuOpen={menuOpen} onToggleMenu={() => setMenuOpen(!menuOpen)} />
        </div>
        <Sidebar open={menuOpen} onNavigate={() => setMenuOpen(false)} />
        <div className="min-w-0 flex-1">
          <div className="hidden lg:block">
            <Topbar apiHealth={apiHealth} liveStatus={liveStatus} unread={unread} notificationRevision={notificationRevision} notificationActions={actions} menuOpen={menuOpen} onToggleMenu={() => setMenuOpen(!menuOpen)} />
          </div>
          <main ref={mainRef} id="main-content" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-8 outline-none sm:px-6 lg:p-10">
            <Outlet context={{ unread, revision: notificationRevision, refresh: refreshNotifications, actions, live, apiHealth } satisfies DashboardNotifications} />
          </main>
        </div>
      </div>
    </div>
  );
}
