import { compactField } from '../components/ui/fieldStyles';
import { useCallback, useMemo, useState } from 'react';
import { Activity, Bell, Clock, Gauge, Network, Radar, ScanLine, ShieldAlert, ShieldCheck, Waves } from 'lucide-react';
import { Link } from 'react-router';
import { getActiveAlerts } from '../api/alerts';
import type { LiveEvent } from '../api/liveEvents';
import LiveSeriesPanel from '../components/monitoring/LiveSeriesPanel';
import HostDistribution from '../components/overview/HostDistribution';
import StatusPanel from '../components/overview/StatusPanel';
import MetricCard from '../components/ui/MetricCard';
import PageHeader from '../components/ui/PageHeader';
import StatusBadge from '../components/ui/StatusBadge';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useDashboardNotifications from '../hooks/useDashboardNotifications';
import useHostOverviews from '../hooks/useHostOverviews';
import useLiveRefresh from '../hooks/useLiveRefresh';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import { severityBadge } from '../utils/alerts';
import { formatAlertType, formatDateTime, formatMs, formatPercent, formatRelative } from '../utils/format';
import { countHosts, networkStats, recentAlerts } from '../utils/overview';

const isAlertEvent = (event: LiveEvent) => event.event === 'ALERT_UPDATE';
const field = compactField;

const quickLinks = [
  { to: '/hosts', label: 'Hosts', icon: Network },
  { to: '/monitoring', label: 'Monitoring', icon: Activity },
  { to: '/discovery', label: 'Discovery', icon: Radar },
  { to: '/port-scanner', label: 'Port Scanner', icon: ScanLine },
  { to: '/alerts', label: 'Alerts', icon: ShieldAlert },
  { to: '/notifications', label: 'Notifications', icon: Bell },
];

export default function OverviewPage() {
  const { live, apiHealth, unread } = useDashboardNotifications();
  const hosts = useHostOverviews();
  const jobs = useMonitoringJobs();
  const alerts = useAsync(getActiveAlerts, 'overview-active-alerts');
  useLiveRefresh(alerts.refresh, isAlertEvent);
  const [chartHost, setChartHost] = useState<number | null>(null);

  const hostRows = hosts.state.status === 'success' ? hosts.state.data : null;
  const activeJobs = jobs.state.status === 'success' ? jobs.state.data.filter((job) => !job.paused).length : 0;
  const counts = hostRows ? countHosts(hostRows) : null;
  const stats = hostRows ? networkStats(hostRows) : null;
  const alertList = alerts.state.status === 'success' ? alerts.state.data : null;
  const critical = alertList?.filter((alert) => alert.severity === 'CRITICAL').length ?? null;
  const warning = alertList?.filter((alert) => alert.severity === 'WARNING').length ?? null;
  const hostById = useMemo(() => new Map((hostRows ?? []).map(({ host }) => [host.id, host])), [hostRows]);

  // Chart candidates: hosts with at least one measurement; prefer one under scheduled monitoring.
  const measured = useMemo(() => (hostRows ?? []).filter(({ latest }) => latest !== null), [hostRows]);
  const defaultChartHost = useCallback(() => {
    const monitored = new Set(jobs.state.status === 'success' ? jobs.state.data.filter((job) => !job.paused).map((job) => job.host_id) : []);
    return (measured.find(({ host }) => monitored.has(host.id)) ?? measured[0])?.host.id ?? null;
  }, [jobs.state, measured]);
  const selectedChartHost = chartHost !== null && measured.some(({ host }) => host.id === chartHost) ? chartHost : defaultChartHost();
  const chartLabel = hostById.get(selectedChartHost ?? -1)?.ip_address ?? '';

  const apiItem = { checking: ['Checking', 'unknown'], reachable: ['Reachable', 'success'], unavailable: ['Unavailable', 'critical'] } as const;
  const liveItem = { connected: ['Connected', 'success'], connecting: ['Connecting', 'unknown'], reconnecting: ['Reconnecting', 'warning'] } as const;

  return (
    <>
      <PageHeader title="Overview" description="Current state of the monitored network, computed from data stored by the backend." />

      <div className="mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard label="Registered hosts" icon={<Network size={16} />} value={counts?.total ?? null} />
        <MetricCard label="Active alerts" icon={<ShieldAlert size={16} />} value={alertList?.length ?? null}
          hint={alertList ? `${critical} critical · ${warning} warning` : undefined} />
        <MetricCard label="Scheduled monitoring" icon={<Clock size={16} />} value={jobs.state.status === 'success' ? jobs.state.data.length : null}
          hint={jobs.state.status === 'success' ? `${activeJobs} active · ${jobs.state.data.length - activeJobs} paused` : undefined} />
        <MetricCard label="Unread notifications" icon={<Bell size={16} />} value={unread.status === 'success' ? unread.count : null} />
        <MetricCard label="Average latency" icon={<Gauge size={16} />} value={stats?.avgLatency == null ? null : formatMs(stats.avgLatency)}
          hint={stats && stats.measuredHosts > 0 ? `Latest check of ${stats.measuredHosts} measured ${stats.measuredHosts === 1 ? 'host' : 'hosts'}` : undefined} />
        <MetricCard label="Average packet loss" icon={<Waves size={16} />} value={stats?.avgPacketLoss == null ? null : formatPercent(stats.avgPacketLoss)}
          hint={stats && stats.measuredHosts > 0 ? 'Same hosts, latest check' : undefined} />
        <div className="col-span-2 rounded-lg border border-border bg-surface p-5">
          <p className="text-sm text-muted">Host reachability</p>
          <div className="mt-3">
            {hosts.state.status === 'loading' && <p className="text-sm text-muted">Loading…</p>}
            {hosts.state.status === 'error' && <p className="text-sm text-warning">Host data unavailable.</p>}
            {counts && (counts.total === 0 ? <p className="text-sm text-muted">No hosts registered yet.</p> : <HostDistribution counts={counts} />)}
          </div>
        </div>
      </div>

      <div className="mt-8 grid gap-6 xl:grid-cols-3">
        <section aria-labelledby="recent-alerts-title" className="xl:col-span-2">
          <div className="mb-4 flex items-center justify-between gap-3">
            <h2 id="recent-alerts-title" className="text-lg font-semibold">Recent active alerts</h2>
            <Link to="/alerts" className="text-sm text-primary hover:underline">All alerts</Link>
          </div>
          {alerts.state.status === 'loading' && <LoadingState label="Loading alerts…" />}
          {alerts.state.status === 'error' && <ErrorState error={alerts.state.error} title="Unable to load alerts" onRetry={alerts.reload} />}
          {alertList && (alertList.length === 0
            ? <EmptyState icon={<ShieldCheck size={24} />} title="No active alerts" description="All monitored hosts are within the configured thresholds." />
            : (
              <ul className="divide-y divide-border rounded-lg border border-border bg-surface">
                {recentAlerts(alertList, 5).map((alert) => {
                  const host = hostById.get(alert.host_id);
                  return (
                    <li key={alert.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
                      <StatusBadge {...severityBadge(alert.severity)} />
                      <Link to={`/alerts?alert=${alert.id}`} className="hover:text-primary hover:underline">{formatAlertType(alert.alert_type)}</Link>
                      <span className="font-mono text-muted">{host?.ip_address ?? `Host #${alert.host_id}`}</span>
                      <time className="ml-auto text-xs text-muted" dateTime={alert.triggered_at} title={formatDateTime(alert.triggered_at)}>{formatRelative(alert.triggered_at)}</time>
                      {alert.acknowledged_at && <span className="text-xs text-muted">Acknowledged</span>}
                    </li>
                  );
                })}
              </ul>
            ))}
        </section>

        <div className="space-y-6">
          <StatusPanel title="System status" items={[
            { label: 'REST API', value: apiItem[apiHealth][0], tone: apiItem[apiHealth][1] },
            { label: 'Live updates (WebSocket)', value: liveItem[live.status][0], tone: liveItem[live.status][1] },
            { label: 'Scheduled monitoring', to: '/monitoring', ...(jobs.state.status === 'success'
              ? { value: jobs.state.data.length === 0 ? 'None' : `${activeJobs} active${jobs.state.data.length > activeJobs ? `, ${jobs.state.data.length - activeJobs} paused` : ''}`, tone: activeJobs > 0 ? 'running' as const : 'unknown' as const }
              : { value: jobs.state.status === 'loading' ? 'Loading' : 'Unavailable', tone: 'unknown' as const }) },
          ]} />
          <nav aria-label="Quick links" className="rounded-lg border border-border bg-surface p-5">
            <h2 className="text-sm font-medium text-muted">Quick links</h2>
            <ul className="mt-3 grid grid-cols-2 gap-2">
              {quickLinks.map(({ to, label, icon: Icon }) => (
                <li key={to}><Link to={to} className="flex min-h-11 items-center gap-2 rounded-md border border-border px-3 text-sm hover:border-primary hover:text-primary">
                  <Icon size={16} aria-hidden="true" />{label}</Link></li>
              ))}
            </ul>
          </nav>
        </div>
      </div>

      {hostRows && (measured.length === 0
        ? <div className="mt-8"><EmptyState icon={<Activity size={24} />} title="No ICMP measurements yet" description="Run a check or start monitoring a host to see latency and packet loss trends." /></div>
        : selectedChartHost !== null && (
          <LiveSeriesPanel key={selectedChartHost} hostId={selectedChartHost} label={chartLabel} actions={
            <label className="flex items-center gap-2 text-xs text-muted">Host
              <select value={selectedChartHost} onChange={(e) => setChartHost(Number(e.target.value))} className={field}>
                {measured.map(({ host }) => <option key={host.id} value={host.id}>{host.ip_address}</option>)}
              </select>
            </label>} />
        ))}
    </>
  );
}
