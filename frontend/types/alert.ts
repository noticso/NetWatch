export type AlertSeverity = 'WARNING' | 'CRITICAL' | (string & {});

export interface ActiveAlert {
  id: number;
  host_id: number;
  alert_type: string;
  severity: AlertSeverity;
  triggered_at: string;
  acknowledged_at: string | null;
}

export interface AlertHistoryEntry extends ActiveAlert {
  resolved_at: string | null;
}
