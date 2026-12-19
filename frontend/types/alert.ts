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

/** GET /alerts/{id}: same shape as a history entry, active or resolved. */
export type AlertDetail = AlertHistoryEntry;

/** GET/PUT /alerts/config. */
export interface AlertConfig {
  /** Milliseconds; average RTT above this is anomalous. */
  latency_threshold: number;
  /** Percent (0, 100]. */
  packet_loss_threshold: number;
  /** Consecutive anomalous checks before an alert opens. */
  failure_threshold: number;
  /** Consecutive normal checks before an alert resolves. */
  recovery_threshold: number;
}
