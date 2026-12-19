import { Link } from 'react-router';
import { filterField } from '../ui/fieldStyles';
import { useCallback, useMemo, useState } from 'react';
import { History } from 'lucide-react';
import { getAlertHistory } from '../../api/alerts';
import type { LiveEvent } from '../../api/liveEvents';
import type { Host } from '../../types/host';
import useAsync from '../../hooks/useAsync';
import useLiveRefresh from '../../hooks/useLiveRefresh';
import { formatDuration, resolutionBadge, severityBadge } from '../../utils/alerts';
import { formatAlertType, formatDateTime } from '../../utils/format';
import StatusBadge from '../ui/StatusBadge';
import { EmptyState, ErrorState, LoadingState } from '../ui/StateViews';

const field = filterField;
const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3 whitespace-nowrap';
// The backend filters by host and limit only; more filters will plug in here.
const HISTORY_LIMIT = 100;

type StatusFilter = 'all' | 'active' | 'resolved';

/** `revision` changes after local actions (e.g. acknowledgement) that emit no live event. */
export default function AlertHistoryPanel({ hosts, revision }: { hosts: Host[]; revision: number }) {
  const [hostId, setHostId] = useState<number | null>(null);
  const [status, setStatus] = useState<StatusFilter>('all');
  const current = hostId ?? hosts[0]?.id ?? null;
  const history = useAsync((signal) => (current === null ? Promise.resolve([]) : getAlertHistory(current, HISTORY_LIMIT, signal)), `alert-history:${current}:${revision}`);
  const matches = useCallback((event: LiveEvent) => event.event === 'ALERT_UPDATE' && event.data.host_id === current, [current]);
  useLiveRefresh(history.refresh, matches);

  const rows = useMemo(() => (history.state.status === 'success' ? history.state.data : [])
    .filter((alert) => status === 'all' || (status === 'resolved') === (alert.resolved_at !== null)), [history.state, status]);

  return (
    <section aria-labelledby="alert-history-title" className="mt-10">
      <h2 id="alert-history-title" className="mb-4 text-lg font-semibold">Alert history by host</h2>
      {hosts.length === 0 ? <EmptyState icon={<History size={24} />} title="No registered hosts" /> : (
        <>
          <div className="mb-4 flex flex-wrap gap-3">
            <label><span className="sr-only">Host</span>
              <select value={current ?? ''} onChange={(e) => setHostId(Number(e.target.value))} className={`${field} font-mono`}>
                {hosts.map((host) => <option key={host.id} value={host.id}>{host.ip_address}{host.hostname && host.hostname !== host.ip_address ? ` (${host.hostname})` : ''}</option>)}
              </select>
            </label>
            <label><span className="sr-only">Status</span>
              <select value={status} onChange={(e) => setStatus(e.target.value as StatusFilter)} className={field}>
                <option value="all">Active and resolved</option><option value="active">Active only</option><option value="resolved">Resolved only</option>
              </select>
            </label>
          </div>
          {history.state.status === 'loading' && <LoadingState label="Loading alert history…" />}
          {history.state.status === 'error' && <ErrorState error={history.state.error} title="Unable to load alert history" onRetry={history.reload} />}
          {history.state.status === 'success' && (rows.length === 0
            ? <EmptyState title={history.state.data.length === 0 ? 'No alerts recorded for this host' : 'No alerts match this filter'} />
            : (
              <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
                <table className="w-full text-left text-sm">
                  <caption className="sr-only">Alert history</caption>
                  <thead className="border-b border-border text-muted">
                    <tr><th scope="col" className={th}>Severity</th><th scope="col" className={th}>Alert</th><th scope="col" className={th}>Status</th>
                      <th scope="col" className={th}>Triggered</th><th scope="col" className={th}>Resolved</th><th scope="col" className={th}>Duration</th><th scope="col" className={th}>Acknowledged</th></tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {rows.map((alert) => (
                      <tr key={alert.id}>
                        <td className={td}><StatusBadge {...severityBadge(alert.severity)} /></td>
                        <td className={td}><Link to={`/alerts/${alert.id}`} className="hover:text-primary hover:underline">{formatAlertType(alert.alert_type)} <span className="ml-1 text-xs text-muted">#{alert.id}</span></Link></td>
                        <td className={td}><StatusBadge {...resolutionBadge(alert)} /></td>
                        <td className={td}>{formatDateTime(alert.triggered_at)}</td>
                        <td className={td}>{alert.resolved_at ? formatDateTime(alert.resolved_at) : '—'}</td>
                        <td className={`${td} font-mono tabular-nums`}>{alert.resolved_at ? formatDuration(alert.triggered_at, alert.resolved_at) : '—'}</td>
                        <td className={td}>{alert.acknowledged_at ? <span className="text-info" title="Acknowledged">{formatDateTime(alert.acknowledged_at)}</span> : <span className="text-muted">Not acknowledged</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          {history.state.status === 'success' && history.state.data.length === HISTORY_LIMIT && <p className="mt-2 text-xs text-muted">Showing the latest {HISTORY_LIMIT} alerts for this host.</p>}
        </>
      )}
    </section>
  );
}
