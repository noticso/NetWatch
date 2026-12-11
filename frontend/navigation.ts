import { Activity, Bell, Clock, History, LayoutDashboard, Network, Radar, ScanLine, Settings, ShieldAlert } from 'lucide-react';

// Routes and sidebar share labels and destinations.
export const navigationItems = [
  { path: '/', label: 'Overview', icon: LayoutDashboard },
  { path: '/hosts', label: 'Hosts', icon: Network },
  { path: '/monitoring', label: 'Monitoring', icon: Activity },
  { path: '/discovery', label: 'Discovery', icon: Radar },
  { path: '/port-scanner', label: 'Port Scanner', icon: ScanLine },
  { path: '/alerts', label: 'Alerts', icon: ShieldAlert },
  { path: '/notifications', label: 'Notifications', icon: Bell },
  { path: '/scheduler', label: 'Scheduler', icon: Clock },
  { path: '/history', label: 'History', icon: History },
  { path: '/settings', label: 'Settings', icon: Settings },
] as const;
