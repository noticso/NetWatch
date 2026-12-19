import { useCallback, useState } from 'react';
import { ArrowLeft, Check, RefreshCw } from 'lucide-react';
import { Link, useParams } from 'react-router';
import { acknowledgeAlert, getAlert } from '../api/alerts';
import { ApiError } from '../api/client';
import { getHosts } from '../api/hosts';
import type { LiveEvent } from '../api/liveEvents';
import Button from '../components/ui/Button';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import PageHeader from '../components/ui/PageHeader';
import StatusBadge from '../components/ui/StatusBadge';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useLiveRefresh from '../hooks/useLiveRefresh';
import { acknowledgementBadge, formatDuration, parseAlertId, resolutionBadge, severityBadge } from '../utils/alerts';
import { describeError } from '../utils/errors';
import { formatAlertType, formatDateTime } from '../utils/format';

function Step({ label, at, tone }: { label: string; at: string | null; tone: string }) {
  return (
    <li className="flex items-start gap-3">
      <span aria-hidden="true" className={`mt-1.5 size-2.5 shrink-0 rounded-full ${at ? tone : 'border border-border'}`} />
      <div>
        <p className={`text-sm font-medium ${at ? '' : 'text-muted'}`}>{label}</p>
        <p className="text-xs text-muted">{at ? <time dateTime={at}>{formatDateTime(at)}</time> : 'Not yet'}</p>
      </div>
    </li>
  );
}

export default function AlertDetailPage() {
  const { alertId: raw } = useParams();
  const alertId = parseAlertId(raw);
  const alert = useAsync((signal) => (alertId === null ? Promise.reject(new ApiError(404, 'Invalid alert ID')) : getAlert(alertId, signal)), `alert:${raw}`);
  const hosts = useAsync(getHosts, 'hosts');
  const [message, setMessage] = useState<Message | null>(null);
  const [acking, setAcking] = useState(false);

  const data = alert.state.status === 'success' ? alert.state.data : null;
  const matches = useCallback((event: LiveEvent) => event.event === 'ALERT_UPDATE' && data !== null && event.data.host_id === data.host_id, [data]);
  useLiveRefresh(alert.refresh, matches);
  const notFound = alert.state.status === 'error' && alert.state.error instanceof ApiError && alert.state.error.status === 404;
  const host = data && hosts.state.status === 'success' ? hosts.state.data.find((item) => item.id === data.host_id) ?? null : null;

  async function acknowledge() {
    if (!data) return;
    setAcking(true);
    setMessage(null);
    try {
      const result = await acknowledgeAlert(data.id);
      alert.mutate((current) => ({ ...current, acknowledged_at: result.acknowledged_at }));
      setMessage({ tone: 'success', text: `Alert #${data.id} acknowledged.` });
    } catch (error) {
      const gone = error instanceof ApiError && error.status === 404;
      setMessage({ tone: 'error', text: gone ? `Alert #${data.id} is already acknowledged or resolved.` : describeError(error, 'Unable to acknowledge the alert') });
      alert.refresh();
    } finally {
      setAcking(false);
    }
  }

  return (
    <>
      <Link to="/alerts" className="mb-4 inline-flex items-center gap-1 text-sm text-muted hover:text-foreground"><ArrowLeft size={16} aria-hidden="true" />All alerts</Link>
      <PageHeader title={data ? `${formatAlertType(data.alert_type)} #${data.id}` : `Alert #${raw ?? ''}`}
        actions={<>
          {data && !data.resolved_at && !data.acknowledged_at && (
            <Button variant="primary" icon={<Check size={16} aria-hidden="true" />} loading={acking} onClick={acknowledge}>Acknowledge</Button>
          )}
          <Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={() => { alert.reload(); hosts.reload(); }} loading={alert.state.status === 'loading'}>Refresh</Button>
        </>} />
      {message && <div className="mt-4"><InlineMessage message={message} /></div>}
      <div className="mt-6" aria-busy={alert.state.status === 'loading'}>
        {alert.state.status === 'loading' && <LoadingState label="Loading alert…" />}
        {notFound && <EmptyState title="Alert not found" description="No alert with this identifier exists in NetWatch." action={<Link to="/alerts" className="text-sm text-primary hover:underline">Go to alerts</Link>} />}
        {alert.state.status === 'error' && !notFound && <ErrorState error={alert.state.error} title="Unable to load the alert" onRetry={alert.reload} />}
        {data && (
          <div className="grid gap-4 lg:grid-cols-3">
            <section aria-labelledby="alert-summary" className="rounded-lg border border-border bg-surface p-5 lg:col-span-2">
              <h2 id="alert-summary" className="sr-only">Summary</h2>
              <div className="flex flex-wrap gap-2">
                <StatusBadge {...severityBadge(data.severity)} />
                <StatusBadge {...resolutionBadge(data)} />
                <StatusBadge {...acknowledgementBadge(data)} />
              </div>
              <dl className="mt-5 grid gap-4 text-sm sm:grid-cols-2">
                <div><dt className="text-muted">Type</dt><dd className="mt-1">{formatAlertType(data.alert_type)}</dd></div>
                <div><dt className="text-muted">Host</dt><dd className="mt-1 font-mono">
                  {host
                    ? <Link to={`/hosts/${host.ip_address}`} className="text-primary hover:underline">{host.ip_address}{host.hostname ? ` (${host.hostname})` : ''}</Link>
                    : hosts.state.status === 'loading' ? <span className="text-muted">Loading…</span> : <span className="text-muted">Host #{data.host_id}</span>}
                </dd></div>
                <div><dt className="text-muted">Duration</dt><dd className="mt-1 font-mono tabular-nums">{data.resolved_at ? formatDuration(data.triggered_at, data.resolved_at) : <span className="text-muted">Still active</span>}</dd></div>
              </dl>
              <p className="mt-5 text-xs text-muted">Acknowledging records that someone has seen the alert; it does not resolve it. The backend resolves an alert after enough normal checks.</p>
            </section>
            <section aria-labelledby="alert-timeline" className="rounded-lg border border-border bg-surface p-5">
              <h2 id="alert-timeline" className="font-medium">Timeline</h2>
              <ol className="mt-4 space-y-4">
                <Step label="Triggered" at={data.triggered_at} tone="bg-critical" />
                <Step label="Acknowledged" at={data.acknowledged_at} tone="bg-info" />
                <Step label="Resolved" at={data.resolved_at} tone="bg-success" />
              </ol>
            </section>
          </div>
        )}
      </div>
    </>
  );
}
