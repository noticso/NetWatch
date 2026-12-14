import { useMemo, useState } from 'react';
import { Activity, RefreshCw, WifiOff } from 'lucide-react';
import { runICMPCheck } from '../api/monitoring';
import { createMonitoringJob, deleteMonitoringJob, pauseMonitoringJob, resumeMonitoringJob, updateMonitoringJobInterval, upsertJob } from '../api/scheduler';
import EditIntervalDialog from '../components/monitoring/EditIntervalDialog';
import LiveSeriesPanel from '../components/monitoring/LiveSeriesPanel';
import MonitoredTargetsTable, { type JobAction, type MonitoredTarget } from '../components/monitoring/MonitoredTargetsTable';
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
import { formatInterval, formatMs, formatPercent } from '../utils/format';
import { jobLabel, sortJobs } from '../utils/jobs';

export default function MonitoringPage() {
  const { live } = useDashboardNotifications();
  const jobs = useMonitoringJobs();
  const hosts = useHostOverviews();
  const [busy, setBusy] = useState<'start' | 'check' | null>(null);
  const [checking, setChecking] = useState<string | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [stopping, setStopping] = useState<{ job: MonitoringJob; busy: boolean } | null>(null);
  const [editing, setEditing] = useState<{ job: MonitoringJob; busy: boolean } | null>(null);
  const [toggling, setToggling] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);

  const overviews = hosts.state.status === 'success' ? hosts.state.data : [];
  const rows: MonitoredTarget[] = useMemo(() => {
    if (jobs.state.status !== 'success') return [];
    const byId = new Map(overviews.map((item) => [item.host.id, item]));
    return sortJobs(jobs.state.data).map((job) => ({ job, overview: byId.get(job.host_id) ?? null }));
  }, [jobs.state, overviews]);
  const knownTargets = useMemo(() => overviews.map(({ host }) => host.ip_address), [overviews]);

  const selectedHostId = selected !== null && rows.some(({ job }) => job.host_id === selected) ? selected : rows[0]?.job.host_id ?? null;
  const selectedLabel = rows.find(({ job }) => job.host_id === selectedHostId)?.job.ip_address ?? '';

  async function start(target: string, interval: number) {
    setBusy('start');
    setMessage(null);
    try {
      const existing = jobs.state.status === 'success' ? jobs.state.data : [];
      const job = await createMonitoringJob(target, interval);
      const updated = existing.some((item) => item.ip_address === job.ip_address);
      jobs.mutate((list) => upsertJob(list, job));
      // A new job may register a new host: re-read host rows so status and charts can match it.
      if (!overviews.some(({ host }) => host.id === job.host_id)) hosts.refresh();
      const where = job.hostname && job.hostname !== job.ip_address ? `${job.hostname} (${job.ip_address})` : job.ip_address;
      setMessage({ tone: 'success', text: updated
        ? `${where} was already monitored: interval set to ${formatInterval(job.interval)}${job.paused ? ', job still paused' : ''}.`
        : `Monitoring ${where} every ${formatInterval(job.interval)}. The first result arrives at the next run.` });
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
      await deleteMonitoringJob(job.ip_address);
      jobs.mutate((list) => list.filter((item) => item.ip_address !== job.ip_address));
      setMessage({ tone: 'success', text: `Deleted the monitoring job of ${jobLabel(job)}. The host and its history are kept.` });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to delete the monitoring job of ${jobLabel(job)}`) });
    } finally {
      setStopping(null);
      jobs.refresh();
    }
  }

  async function saveInterval(interval: number) {
    if (!editing) return;
    const { job } = editing;
    setEditing({ job, busy: true });
    try {
      const updated = await updateMonitoringJobInterval(job.ip_address, interval);
      jobs.mutate((list) => upsertJob(list, updated));
      setMessage({ tone: 'success', text: `${jobLabel(updated)} is now checked every ${formatInterval(updated.interval)}${updated.paused ? ' (job still paused)' : ''}.` });
      setEditing(null);
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to change the interval of ${jobLabel(job)}`) });
      setEditing(null);
      jobs.refresh();
    }
  }

  async function toggle(job: MonitoringJob) {
    setToggling(job.ip_address);
    setMessage(null);
    try {
      const updated = await (job.paused ? resumeMonitoringJob : pauseMonitoringJob)(job.ip_address);
      jobs.mutate((list) => upsertJob(list, updated));
      setMessage({ tone: 'success', text: `${updated.paused ? 'Paused' : 'Resumed'} monitoring of ${jobLabel(updated)}.` });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to ${job.paused ? 'resume' : 'pause'} monitoring of ${jobLabel(job)}`) });
      jobs.refresh();
    } finally {
      setToggling(null);
    }
  }

  function onAction(action: JobAction, job: MonitoringJob) {
    setMessage(null);
    if (action === 'interval') setEditing({ job, busy: false });
    else if (action === 'toggle') void toggle(job);
    else setStopping({ job, busy: false });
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
        <h2 id="targets-title" className="mb-4 text-lg font-semibold">Monitoring jobs</h2>
        {jobs.state.status === 'loading' && <LoadingState label="Loading scheduled monitoring…" />}
        {jobs.state.status === 'error' && <ErrorState title="Unable to load monitoring jobs" error={jobs.state.error} onRetry={jobs.reload} />}
        {jobs.state.status === 'success' && (rows.length === 0
          ? <EmptyState icon={<Activity size={24} />} title="No targets are being monitored" description="Start monitoring a target above; the backend scheduler will check it periodically." />
          : <MonitoredTargetsTable rows={rows} selectedHostId={selectedHostId} checking={checking} toggling={toggling}
              onSelect={setSelected} onCheck={(target) => check(target, false)} onAction={onAction} />)}
        {hosts.state.status === 'error' && <p className="mt-2 text-sm text-warning">Latest results are unavailable: host data could not be loaded.</p>}
      </section>

      {selectedHostId !== null && <LiveSeriesPanel key={selectedHostId} hostId={selectedHostId} label={selectedLabel} />}

      <ConfirmDialog open={stopping !== null} busy={stopping?.busy} title="Delete monitoring job?"
        description={`The backend will stop checking ${stopping ? `${jobLabel(stopping.job)} (${stopping.job.ip_address})` : ''} periodically. The host, its measurements and alerts are kept. To stop temporarily, pause the job instead.`}
        confirmLabel="Delete job" onConfirm={confirmStop} onCancel={() => setStopping(null)} />
      <EditIntervalDialog job={editing?.job ?? null} busy={editing?.busy ?? false} onSave={saveInterval} onCancel={() => setEditing(null)} />
    </>
  );
}
