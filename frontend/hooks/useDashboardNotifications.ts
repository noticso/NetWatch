import { useOutletContext } from 'react-router';
import type { NotificationActions } from './useNotificationActions';
import type { UnreadState } from './useUnreadNotifications';
import type { LiveChannel } from './useLiveConnection';

export interface DashboardNotifications {
  unread: UnreadState;
  revision: number;
  refresh: () => void;
  actions: NotificationActions;
  live: LiveChannel;
}

export default function useDashboardNotifications() {
  return useOutletContext<DashboardNotifications>();
}
