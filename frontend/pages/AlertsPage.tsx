import { useCallback, useEffect, useMemo, useState } from 'react';
import { RefreshCw, Settings2, ShieldCheck } from 'lucide-react';
import { Link, useSearchParams } from 'react-router';
import { acknowledgeAlert, getActiveAlerts } from '../api/alerts';
import { ApiError } from '../api/client';
import { getHosts } from '../api/hosts';
import type { LiveEvent } from '../api/liveEvents';
import ActiveAlertsTable from '../components/alerts/ActiveAlertsTable';
import AlertHistoryPanel from '../components/alerts/AlertHistoryPanel';
import Button from '../components/ui/Button';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import MetricCard from '../components/ui/MetricCard';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useLiveRefresh from '../hooks/useLiveRefresh';
import type { ActiveAlert } from '../types/alert';
import { filterActiveAlerts, summarizeAlerts, type ActiveAlertFilter } from '../utils/alerts';
import { describeError } from '../utils/errors';

const field = 'min-h-11 rounded-md border border-border bg-surface px-3 text-sm focus-visible:border-primary focus-visible:outline-none';
const isAlertEvent = (event: LiveEvent) => event.event === 'ALERT_UPDATE';

export default function AlertsPage() {
  const active = useAsync(getActiveAlerts, 'active-alerts');
  const hosts = useAsync(getHosts, 'hosts');
  useLiveRefresh(active.refresh, isAlertEvent);
  const [filter, setFilter] = useState<ActiveAlertFilter>({ severity: 'all', acknowledged: 'all' });
  const [pendingId, setPendingId] = useState<number | null>(null);
  const [ackRevision, setAckRevision] = useState(0);
  const [message, setMessage] = useState<Message | null>(null);
  const [params] = useSearchParams();
  const highlightId = Number(params.get('alert')) || null;

  const hostList = hosts.state.status === 'success' ? hosts.state.data : [];
  const hostMap = useMemo(() => new Map(hostList.map((host) => [host.id, host])), [hostList]);
  // An alert can belong to a host registered after this page loaded.
  const isUnknownHostAlert = useCallback((event: LiveEvent) => event.event === 'ALERT_UPDATE' && !hostMap.has(event.data.host_id), [hostMap]);
  useLiveRefresh(hosts.refresh, isUnknownHostAlert);
  const alerts = active.state.status === 'success' ? active.state.data : [];
  const summary = summarizeAlerts(alerts);
  const visible = filterActiveAlerts(alerts, filter);
  const linkedActive = highlightId !== null && alerts.some((alert) => alert.id === highlightId);

  // Bring an alert opened from a notification into view.
  useEffect(() => {
    if (linkedActive) document.getElementById(`alert-${highlightId}`)?.scrollIntoView({ block: 'center' });
  }, [linkedActive, highlightId]);

  const acknowledge = useCallback(async (alert: ActiveAlert) => {
    setPendingId(alert.id);
    setMessage(null);
    try {
      const result = await acknowledgeAlert(alert.id);
      active.mutate((list) => list.map((item) => (item.id === alert.id ? { ...item, acknowledged_at: result.acknowledged_at } : item)));
      setMessage({ tone: 'success', text: `Alert #${alert.id} acknowledged.` });
      setAckRevision((value) => value + 1);
    } catch (error) {
      const gone = error instanceof ApiError && error.status === 404;
      setMessage({ tone: 'error', text: gone ? `Alert #${alert.id} is already acknowledged or resolved.` : describeError(error, `Unable to acknowledge alert #${alert.id}`) });
      active.refresh();
    } finally {
      setPendingId(null);
    }
  }, [active]);

  return (
    <>
      <PageHeader title="Alerts" description="Anomalies detected by the backend alert engine. Severity is assigned by the backend."
        actions={<>
          <Link to="/settings" className="inline-flex min-h-11 items-center gap-2 rounded-md border border-border px-4 text-sm text-muted hover:border-primary hover:text-foreground"><Settings2 size={16} aria-hidden="true" />Thresholds</Link>
          <Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={() => { active.reload(); hosts.reload(); }} loading={active.state.status === 'loading'}>Refresh</Button>
        </>} />

      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <MetricCard label="Active alerts" value={active.state.status === 'success' ? summary.total : null} />
        <MetricCard label="Critical" value={active.state.status === 'success' ? summary.critical : null} />
        <MetricCard label="Warning" value={active.state.status === 'success' ? summary.warning : null} />
        <MetricCard label="Not acknowledged" value={active.state.status === 'success' ? summary.unacknowledged : null} />
      </div>

      <section aria-labelledby="active-title" className="mt-8">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 id="active-title" className="text-lg font-semibold">Active alerts</h2>
          <div className="flex flex-wrap gap-3">
            <label><span className="sr-only">Severity</span>
              <select value={filter.severity} onChange={(e) => setFilter({ ...filter, severity: e.target.value as ActiveAlertFilter['severity'] })} className={field}>
                <option value="all">All severities</option><option value="CRITICAL">Critical</option><option value="WARNING">Warning</option>
              </select>
            </label>
            <label><span className="sr-only">Acknowledgement</span>
              <select value={filter.acknowledged} onChange={(e) => setFilter({ ...filter, acknowledged: e.target.value as ActiveAlertFilter['acknowledged'] })} className={field}>
                <option value="all">Any acknowledgement</option><option value="no">Not acknowledged</option><option value="yes">Acknowledged</option>
              </select>
            </label>
          </div>
        </div>
        <div className="mb-3"><InlineMessage message={message} /></div>
        {highlightId !== null && active.state.status === 'success' && !linkedActive && (
          <p role="status" className="mb-3 rounded-md border border-border bg-surface px-3 py-2 text-sm text-muted">
            Alert #{highlightId} is no longer active. Resolved alerts are listed in the host history below.
          </p>
        )}
        {active.state.status === 'loading' && <LoadingState label="Loading active alerts…" />}
        {active.state.status === 'error' && <ErrorState title="Unable to load active alerts" description={describeError(active.state.error, 'Request failed')} onRetry={active.reload} />}
        {active.state.status === 'success' && (alerts.length === 0
          ? <EmptyState icon={<ShieldCheck size={24} />} title="No active alerts" description="All monitored hosts are within the configured thresholds." />
          : visible.length === 0
            ? <EmptyState title="No active alerts match the filters" />
            : <ActiveAlertsTable alerts={visible} hosts={hostMap} highlightId={highlightId} pendingId={pendingId} onAcknowledge={acknowledge} />)}
      </section>

      {hosts.state.status === 'error' && <div className="mt-10"><ErrorState title="Unable to load hosts for the alert history" onRetry={hosts.reload} /></div>}
      {hosts.state.status === 'success' && <AlertHistoryPanel hosts={hostList} revision={ackRevision} />}
    </>
  );
}
