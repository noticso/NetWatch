import { BrowserRouter, Route, Routes } from 'react-router';
import DashboardLayout from './layouts/DashboardLayout';
import { navigationItems } from './navigation';
import SectionPlaceholder from './pages/SectionPlaceholder';
import HostsPage from './pages/HostsPage';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<DashboardLayout />}>
          {navigationItems.map(({ path, label }) => (
            <Route key={path} path={path} element={path === '/hosts' ? <HostsPage /> : <SectionPlaceholder title={label} />} />
          ))}
          <Route path="*" element={<SectionPlaceholder title="Page not found" notFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
