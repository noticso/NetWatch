import { lazy, Suspense } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router';
import DashboardLayout from './layouts/DashboardLayout';
import { navigationItems } from './navigation';
import SectionPlaceholder from './pages/SectionPlaceholder';
import HostsPage from './pages/HostsPage';
import NotificationsPage from './pages/NotificationsPage';
import { LoadingState } from './components/ui/StateViews';

// Charts are heavy: load the detail page (and Recharts) only when opened.
const HostDetailPage = lazy(() => import('./pages/HostDetailPage'));
const MonitoringPage = lazy(() => import('./pages/MonitoringPage'));
const DiscoveryPage = lazy(() => import('./pages/DiscoveryPage'));
const PortScannerPage = lazy(() => import('./pages/PortScannerPage'));
const AlertsPage = lazy(() => import('./pages/AlertsPage'));
const AlertDetailPage = lazy(() => import('./pages/AlertDetailPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const OverviewPage = lazy(() => import('./pages/OverviewPage'));

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<DashboardLayout />}>
          <Route path="/" element={<Suspense fallback={<LoadingState label="Loading…" />}><OverviewPage /></Suspense>} />
          <Route path="/hosts" element={<HostsPage />} />
          <Route path="/hosts/:ip" element={<Suspense fallback={<LoadingState label="Loading…" />}><HostDetailPage /></Suspense>} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/monitoring" element={<Suspense fallback={<LoadingState label="Loading…" />}><MonitoringPage /></Suspense>} />
          <Route path="/discovery" element={<Suspense fallback={<LoadingState label="Loading…" />}><DiscoveryPage /></Suspense>} />
          <Route path="/port-scanner" element={<Suspense fallback={<LoadingState label="Loading…" />}><PortScannerPage /></Suspense>} />
          <Route path="/alerts" element={<Suspense fallback={<LoadingState label="Loading…" />}><AlertsPage /></Suspense>} />
          <Route path="/alerts/:alertId" element={<Suspense fallback={<LoadingState label="Loading…" />}><AlertDetailPage /></Suspense>} />
          <Route path="/settings" element={<Suspense fallback={<LoadingState label="Loading…" />}><SettingsPage /></Suspense>} />
          {navigationItems.filter(({ path }) => !['/', '/hosts', '/notifications', '/monitoring', '/discovery', '/port-scanner', '/alerts', '/settings'].includes(path)).map(({ path, label }) => (
            <Route key={path} path={path} element={<SectionPlaceholder title={label} />} />
          ))}
          <Route path="*" element={<SectionPlaceholder title="Page not found" notFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
