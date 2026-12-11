export interface AppNotification {
  id: number;
  alert_id: number;
  event_type: 'TRIGGER' | 'RESOLVE';
  message: string;
  created_at: string;
  read_at: string | null;
}
