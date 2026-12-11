import { NavLink } from 'react-router';
import { navigationItems } from '../navigation';

interface SidebarProps {
  open: boolean;
  onNavigate: () => void;
}

export default function Sidebar({ open, onNavigate }: SidebarProps) {
  return (
    <aside id="sidebar" className={`${open ? 'block' : 'hidden'} border-b border-border bg-surface lg:sticky lg:top-0 lg:block lg:h-dvh lg:w-60 lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-b-0`}>
      <div className="px-6 pt-6 pb-3">
        <p className="text-xs font-semibold tracking-widest text-muted uppercase">Workspace</p>
        <p className="mt-1 text-sm text-muted">Network operations</p>
      </div>
      <nav aria-label="Main navigation" className="space-y-1 px-3 pb-6">
        {navigationItems.map(({ path, label, icon: Icon }) => (
          <NavLink key={path} to={path} end={path === '/'} onClick={onNavigate}
            className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-md border px-3 py-2 text-sm transition-colors ${isActive ? 'border-primary/25 bg-primary/10 font-medium text-primary' : 'border-transparent text-muted hover:bg-background hover:text-foreground'}`}>
            <Icon size={18} aria-hidden="true" />
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
