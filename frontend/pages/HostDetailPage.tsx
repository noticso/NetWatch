import { useState } from 'react';
import { ArrowLeft, Pencil, RefreshCw, Trash2 } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router';
import { deleteHost, describeHostConflict } from '../api/hosts';
import HostFormDialog from '../components/hosts/HostFormDialog';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import { describeError } from '../utils/errors';
import { ApiError } from '../api/client';
import { getHostDetail, type HostDetail } from '../api/hostDetail';
import { LatencyChart, PacketLossChart } from '../components/charts/MeasurementCharts';
import Button from '../components/ui/Button';
import MetricCard from '../components/ui/MetricCard';
import PageHeader from '../components/ui/PageHeader';
import StatusBadge from '../components/ui/StatusBadge';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import { formatAlertType, formatDateTime, formatInterval, formatMs, formatPercent } from '../utils/format';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import type { MonitoringJob } from '../types/scheduler';
import { jobStatusDisplay } from '../utils/jobs';
import { reachabilityDisplay, severityDisplay } from '../utils/hostStatus';

import { isIPv4 } from '../utils/validation';

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="mt-10"><h2 className="mb-4 text-lg font-semibold">{title}</h2>{children}</section>;
}

const th = 'px-4 py-3 font-medium whitespace-nowrap sm:px-6';
const td = 'px-4 py-3 sm:px-6';

function Detail({ data, job }: { data: HostDetail; job: MonitoringJob | null | undefined }) {
  const latest = data.measurements[0] ?? null;
  const reachability = reachabilityDisplay[data.host.reachability];
  const { severity } = data.host;
  const chronological = [...data.measurements].reverse();

  return (
    <>
      <div className="flex flex-wrap items-center gap-3 text-sm text-muted">
        <StatusBadge tone={reachability.tone} label={reachability.label} />
        {severity && <StatusBadge tone={severityDisplay[severity].tone} label={`${severityDisplay[severity].label} alert`} />}
        {job !== undefined && (job
          ? <Link to="/monitoring" className="inline-flex items-center gap-2 hover:text-foreground"><StatusBadge {...jobStatusDisplay(job)} />every {formatInterval(job.interval)}</Link>
          : <span>Not scheduled</span>)}
        <span>Hostname: <span className="text-foreground">{data.host.hostname || 'Not available'}</span></span>
        <span>Last check: <span className="text-foreground">{latest ? formatDateTime(latest.timestamp) : 'Never measured'}</span></span>
      </div>

      <Section title="Latest measurement">
        {latest ? (
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <MetricCard label="RTT min" value={latest.rtt_min === null ? null : formatMs(latest.rtt_min)} />
            <MetricCard label="RTT avg" value={latest.rtt_avg === null ? null : formatMs(latest.rtt_avg)} />
            <MetricCard label="RTT max" value={latest.rtt_max === null ? null : formatMs(latest.rtt_max)} />
            <MetricCard label="Packet loss" value={formatPercent(latest.packet_loss)} />
            <MetricCard label="Packets sent" value={latest.packets_sent} />
            <MetricCard label="Packets received" value={latest.packets_received} />
            <MetricCard label="Packets lost" value={latest.packets_lost} />
            <MetricCard label="Stored measurements" value={data.measurements.length} hint="Up to the latest 100" />
          </div>
        ) : <EmptyState title="No measurements yet" description="Run a check or start monitoring from the Monitoring page." />}
      </Section>

      {chronological.length > 1 && (
        <Section title="Trend">
          <div className="grid gap-4 xl:grid-cols-2">
            <LatencyChart items={chronological} />
            <PacketLossChart items={chronological} />
          </div>
        </Section>
      )}

      <Section title="Alerts">
        {data.alertHistory.length === 0 ? <EmptyState title="No alerts for this host" /> : (
          <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-muted">
                <tr><th scope="col" className={th}>Type</th><th scope="col" className={th}>Severity</th><th scope="col" className={th}>Triggered</th><th scope="col" className={th}>Resolved</th><th scope="col" className={th}>Acknowledged</th></tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.alertHistory.map((alert) => (
                  <tr key={alert.id}>
                    <td className={td}>{formatAlertType(alert.alert_type)}</td>
                    <td className={td}><StatusBadge tone={alert.severity === 'CRITICAL' ? 'critical' : 'warning'} label={alert.severity === 'CRITICAL' ? 'Critical' : 'Warning'} /></td>
                    <td className={`${td} whitespace-nowrap`}>{formatDateTime(alert.triggered_at)}</td>
                    <td className={`${td} whitespace-nowrap`}>{alert.resolved_at ? formatDateTime(alert.resolved_at) : <StatusBadge tone="critical" label="Active" />}</td>
                    <td className={`${td} whitespace-nowrap text-muted`}>{formatDateTime(alert.acknowledged_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section title="Latest port scan">
        {!data.latestScan ? <EmptyState title="No port scans for this host" description="Use the Port Scanner to check its services." /> : (
          <>
            <p className="mb-3 text-sm text-muted">Scanned {formatDateTime(data.latestScan.scan.timestamp)} · timeout {data.latestScan.scan.timeout}s</p>
            {data.latestScan.results.length === 0 ? <EmptyState title="The scan stored no port results" /> : (
              <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border text-muted">
                    <tr><th scope="col" className={th}>Port</th><th scope="col" className={th}>Protocol</th><th scope="col" className={th}>Status</th><th scope="col" className={th}>Banner</th></tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {data.latestScan.results.map((result) => (
                      <tr key={result.id}>
                        <td className={`${td} font-mono`}>{result.port}</td>
                        <td className={td}>TCP</td>
                        <td className={td}><StatusBadge tone={result.status.toLowerCase() === 'open' ? 'success' : 'unknown'} label={result.status} /></td>
                        <td className={`${td} max-w-md truncate font-mono text-muted`} title={result.banner ?? undefined}>{result.banner ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </Section>
    </>
  );
}

export default function HostDetailPage() {
  const { ip = '' } = useParams();
  const valid = isIPv4(ip);
  const jobs = useMonitoringJobs();
  const { state, reload } = useAsync((signal) => (valid ? getHostDetail(ip, signal) : Promise.reject(new ApiError(404, 'Invalid address'))), `host:${ip}`);
  const notFound = state.status === 'error' && state.error instanceof ApiError && state.error.status === 404;
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState<{ busy: boolean } | null>(null);
  const [message, setMessage] = useState<Message | null>(null);

  const host = state.status === 'success' ? state.data.host : null;
  // undefined: scheduler state unknown; null: no job. The backend still enforces the rule (HTTP 409).
  const job = host && jobs.state.status === 'success' ? jobs.state.data.find((item) => item.host_id === host.id) ?? null : undefined;

  async function confirmDelete() {
    if (!host) return;
    setDeleting({ busy: true });
    try {
      await deleteHost(host.ip_address);
      navigate('/hosts', { state: { notice: `Host ${host.ip_address} deleted.` } });
    } catch (error) {
      setDeleting(null);
      setMessage({ tone: 'error', text: describeHostConflict(error) ?? describeError(error, `Unable to delete ${host.ip_address}`) });
      jobs.refresh();
    }
  }

  return (
    <>
      <Link to="/hosts" className="mb-4 inline-flex items-center gap-1 text-sm text-muted hover:text-foreground"><ArrowLeft size={16} aria-hidden="true" />All hosts</Link>
      <PageHeader title={ip} actions={<>
        {host && <>
          <Button icon={<Pencil size={16} aria-hidden="true" />} onClick={() => { setMessage(null); setEditing(true); }}>Edit hostname</Button>
          <Button className="hover:border-critical hover:text-critical" icon={<Trash2 size={16} aria-hidden="true" />} disabled={Boolean(job)}
            title={job ? 'Delete the monitoring job first' : undefined} onClick={() => { setMessage(null); setDeleting({ busy: false }); }}>Delete host</Button>
        </>}
        <Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={() => { reload(); jobs.reload(); }} loading={state.status === 'loading'}>Refresh</Button>
      </>} />
      {job && <p className="mt-4 text-sm text-muted">This host cannot be deleted while it has a monitoring job{job.paused ? ' (paused)' : ''}. <Link to="/monitoring" className="text-primary hover:underline">Manage it in Monitoring</Link>.</p>}
      {message && <div className="mt-4"><InlineMessage message={message} /></div>}
      <div className="mt-6" aria-busy={state.status === 'loading'}>
        {state.status === 'loading' && <LoadingState label="Loading host details…" />}
        {notFound && <EmptyState title="Host not found" description="This address is not registered in NetWatch." />}
        {state.status === 'error' && !notFound && <ErrorState error={state.error} title="Unable to load host details" onRetry={reload} />}
        {state.status === 'success' && <Detail data={state.data} job={job} />}
      </div>
      <HostFormDialog mode={editing && host ? { kind: 'edit', host } : null} onCancel={() => setEditing(false)}
        onDone={(updated) => {
          setEditing(false);
          setMessage({ tone: 'success', text: updated.hostname ? `Hostname set to ${updated.hostname}.` : 'Hostname removed.' });
          reload(); jobs.refresh();
        }} />
      <ConfirmDialog open={deleting !== null} busy={deleting?.busy} title="Delete host?"
        description={`${ip} will be removed from NetWatch. The backend refuses the deletion if the host has a monitoring job or stored measurements, scans or alerts.`}
        confirmLabel="Delete host" onConfirm={confirmDelete} onCancel={() => setDeleting(null)} />
    </>
  );
}
