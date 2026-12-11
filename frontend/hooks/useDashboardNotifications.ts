import { useOutletContext } from 'react-router';
import type { NotificationActions } from './useNotificationActions';
import type { UnreadState } from './useUnreadNotifications';
import type { LiveChannel } from './useLiveConnection';
import type { ApiHealthStatus } from './useApiHealth';

export interface DashboardNotifications {
  unread: UnreadState;
  revision: number;
  refresh: () => void;
  actions: NotificationActions;
  live: LiveChannel;
  /** Shared REST health check owned by the layout (no extra polling per page). */
  apiHealth: ApiHealthStatus;
}

export default function useDashboardNotifications() {
  return useOutletContext<DashboardNotifications>();
}
