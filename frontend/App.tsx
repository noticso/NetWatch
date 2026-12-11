import { BrowserRouter, Route, Routes } from 'react-router';
import DashboardLayout from './layouts/DashboardLayout';
import { navigationItems } from './navigation';
import SectionPlaceholder from './pages/SectionPlaceholder';
import HostsPage from './pages/HostsPage';
import NotificationsPage from './pages/NotificationsPage';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<DashboardLayout />}>
          <Route path="/hosts" element={<HostsPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          {navigationItems.filter(({ path }) => path !== '/hosts' && path !== '/notifications').map(({ path, label }) => (
            <Route key={path} path={path} element={<SectionPlaceholder title={label} />} />
          ))}
          <Route path="*" element={<SectionPlaceholder title="Page not found" notFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
