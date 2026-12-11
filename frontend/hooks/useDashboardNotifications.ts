import { useOutletContext } from 'react-router';
import type { NotificationActions } from './useNotificationActions';
import type { UnreadState } from './useUnreadNotifications';

export interface DashboardNotifications {
  unread: UnreadState;
  revision: number;
  refresh: () => void;
  actions: NotificationActions;
}

export default function useDashboardNotifications() {
  return useOutletContext<DashboardNotifications>();
}
