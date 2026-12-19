export interface AppNotification {
  id: number;
  alert_id: number;
  event_type: 'TRIGGER' | 'RESOLVE';
  message: string;
  created_at: string;
  read_at: string | null;
  /** Host of the alert, provided by the backend (never parsed from the message). */
  host_id: number;
  ip_address: string;
}
