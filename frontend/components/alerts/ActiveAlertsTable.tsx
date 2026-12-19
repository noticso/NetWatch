import { Check } from 'lucide-react';
import { Link } from 'react-router';
import type { ActiveAlert } from '../../types/alert';
import type { Host } from '../../types/host';
import Button from '../ui/Button';
import StatusBadge from '../ui/StatusBadge';
import { severityBadge } from '../../utils/alerts';
import { formatAlertType, formatDateTime, formatRelative } from '../../utils/format';

interface Props {
  alerts: ActiveAlert[];
  hosts: Map<number, Host>;
  highlightId: number | null;
  pendingId: number | null;
  onAcknowledge: (alert: ActiveAlert) => void;
}

const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3 whitespace-nowrap';

export default function ActiveAlertsTable({ alerts, hosts, highlightId, pendingId, onAcknowledge }: Props) {
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Active alerts</caption>
        <thead className="border-b border-border text-muted">
          <tr><th scope="col" className={th}>Severity</th><th scope="col" className={th}>Alert</th><th scope="col" className={th}>Host</th>
            <th scope="col" className={th}>Triggered</th><th scope="col" className={th}>Acknowledgement</th></tr>
        </thead>
        <tbody className="divide-y divide-border">
          {alerts.map((alert) => {
            const host = hosts.get(alert.host_id);
            return (
              <tr key={alert.id} id={`alert-${alert.id}`} className={alert.id === highlightId ? 'bg-primary/10 outline outline-1 -outline-offset-1 outline-primary' : 'hover:bg-background/50'}>
                <td className={td}><StatusBadge {...severityBadge(alert.severity)} /></td>
                <td className={td}><Link to={`/alerts/${alert.id}`} className="hover:text-primary hover:underline">{formatAlertType(alert.alert_type)} <span className="ml-1 text-xs text-muted">#{alert.id}</span></Link></td>
                <td className={`${td} font-mono`}>{host ? <Link to={`/hosts/${host.ip_address}`} className="hover:text-primary hover:underline">{host.ip_address}</Link> : <span className="text-muted">Host #{alert.host_id}</span>}</td>
                <td className={td}><time dateTime={alert.triggered_at} title={formatDateTime(alert.triggered_at)}>{formatRelative(alert.triggered_at)}</time></td>
                <td className={td}>
                  {alert.acknowledged_at
                    ? <span className="inline-flex items-center gap-1 text-xs text-muted" title={formatDateTime(alert.acknowledged_at)}><Check size={14} aria-hidden="true" />Acknowledged {formatRelative(alert.acknowledged_at)}</span>
                    : <Button className="min-h-9 text-xs" loading={pendingId === alert.id} disabled={pendingId !== null} onClick={() => onAcknowledge(alert)}
                        aria-label={`Acknowledge alert ${alert.id}`}>Acknowledge</Button>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
