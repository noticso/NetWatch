import { useMemo, useState } from 'react';
import { Activity, RefreshCw, WifiOff } from 'lucide-react';
import { runICMPCheck } from '../api/monitoring';
import { createMonitoringJob, deleteMonitoringJob } from '../api/scheduler';
import type { HostOverview } from '../api/hostOverview';
import LiveSeriesPanel from '../components/monitoring/LiveSeriesPanel';
import MonitoredTargetsTable, { type MonitoredTarget } from '../components/monitoring/MonitoredTargetsTable';
import StartMonitoringForm from '../components/monitoring/StartMonitoringForm';
import Button from '../components/ui/Button';
import ConfirmDialog from '../components/ui/ConfirmDialog';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useDashboardNotifications from '../hooks/useDashboardNotifications';
import useHostOverviews from '../hooks/useHostOverviews';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import type { MonitoringJob } from '../types/scheduler';
import { describeError } from '../utils/errors';
import { formatMs, formatPercent } from '../utils/format';

// A job stores the target as typed (IP or hostname); match it to a registered host.
function findHost(overviews: HostOverview[], target: string) {
  return overviews.find(({ host }) => host.ip_address === target || host.hostname === target) ?? null;
}

export default function MonitoringPage() {
  const { live } = useDashboardNotifications();
  const jobs = useMonitoringJobs();
  const hosts = useHostOverviews();
  const [busy, setBusy] = useState<'start' | 'check' | null>(null);
  const [checking, setChecking] = useState<string | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [stopping, setStopping] = useState<{ job: MonitoringJob; busy: boolean } | null>(null);
  const [selected, setSelected] = useState<number | null>(null);

  const overviews = hosts.state.status === 'success' ? hosts.state.data : [];
  const rows: MonitoredTarget[] = useMemo(() => (jobs.state.status === 'success'
    ? [...jobs.state.data].sort((a, b) => a.hostname.localeCompare(b.hostname)).map((job) => ({ job, overview: findHost(overviews, job.hostname) }))
    : []), [jobs.state, overviews]);
  const knownTargets = useMemo(() => overviews.map(({ host }) => host.ip_address), [overviews]);

  const selectedHostId = selected ?? rows.find((row) => row.overview)?.overview?.host.id ?? null;
  const selectedLabel = overviews.find(({ host }) => host.id === selectedHostId)?.host.ip_address ?? '';

  async function start(target: string, interval: number) {
    setBusy('start');
    setMessage(null);
    try {
      const job = await createMonitoringJob(target, interval);
      jobs.mutate((list) => [...list.filter((item) => item.id !== job.id), job]);
      setMessage({ tone: 'success', text: `Monitoring ${job.hostname} every ${job.interval} s. The first result arrives at the next run.` });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to start monitoring ${target}`) });
    } finally {
      setBusy(null);
    }
  }

  async function check(target: string, fromForm: boolean) {
    if (fromForm) setBusy('check'); else setChecking(target);
    setMessage(null);
    try {
      const result = await runICMPCheck(target);
      const outcome = result.packets_received > 0 ? `reachable, avg ${formatMs(result.rtt_avg)}` : 'no reply';
      setMessage({ tone: 'success', text: `${target}: ${outcome}, ${formatPercent(result.packet_loss)} loss (${result.packets_received}/${result.packets_sent} packets).` });
      // Rows normally update from the ICMP_UPDATE broadcast; re-read only if live updates are down.
      if (live.status !== 'connected') hosts.reload();
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Check of ${target} failed`) });
    } finally {
      setBusy(null);
      setChecking(null);
    }
  }

  async function confirmStop() {
    if (!stopping) return;
    const { job } = stopping;
    setStopping({ job, busy: true });
    try {
      await deleteMonitoringJob(job.hostname);
      jobs.mutate((list) => list.filter((item) => item.id !== job.id));
      setMessage({ tone: 'success', text: `Stopped monitoring ${job.hostname}. Stored measurements are kept.` });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to stop monitoring ${job.hostname}`) });
      jobs.refresh();
    } finally {
      setStopping(null);
    }
  }

  return (
    <>
      <PageHeader title="Monitoring" description="Periodic ICMP monitoring runs in the backend; results stream here in real time."
        actions={<Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={() => { jobs.reload(); hosts.reload(); }} loading={jobs.state.status === 'loading'}>Refresh</Button>} />

      {live.status !== 'connected' && (
        <p role="status" className="mt-6 flex items-center gap-2 rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-warning">
          <WifiOff size={16} aria-hidden="true" />Live updates are paused while reconnecting. Data will resynchronize automatically.
        </p>
      )}

      <div className="mt-6 space-y-3">
        <StartMonitoringForm knownTargets={knownTargets} busy={busy} onStart={start} onCheck={(target) => check(target, true)} />
        <InlineMessage message={message} />
      </div>

      <section aria-labelledby="targets-title" className="mt-8" aria-busy={jobs.state.status === 'loading'}>
        <h2 id="targets-title" className="mb-4 text-lg font-semibold">Monitored targets</h2>
        {jobs.state.status === 'loading' && <LoadingState label="Loading scheduled monitoring…" />}
        {jobs.state.status === 'error' && <ErrorState title="Unable to load monitoring jobs" description={describeError(jobs.state.error, 'Request failed')} onRetry={jobs.reload} />}
        {jobs.state.status === 'success' && (rows.length === 0
          ? <EmptyState icon={<Activity size={24} />} title="No targets are being monitored" description="Start monitoring a target above; the backend scheduler will check it periodically." />
          : <MonitoredTargetsTable rows={rows} selectedHostId={selectedHostId} checking={checking}
              onSelect={setSelected} onCheck={(target) => check(target, false)} onStop={(job) => setStopping({ job, busy: false })} />)}
        {hosts.state.status === 'error' && <p className="mt-2 text-sm text-warning">Latest results are unavailable: host data could not be loaded.</p>}
      </section>

      {selectedHostId !== null && <LiveSeriesPanel key={selectedHostId} hostId={selectedHostId} label={selectedLabel} />}

      <ConfirmDialog open={stopping !== null} busy={stopping?.busy} title="Stop monitoring?"
        description={`The backend will stop checking ${stopping?.job.hostname ?? ''} periodically. Stored measurements and alerts are kept.`}
        confirmLabel="Stop monitoring" onConfirm={confirmStop} onCancel={() => setStopping(null)} />
    </>
  );
}
