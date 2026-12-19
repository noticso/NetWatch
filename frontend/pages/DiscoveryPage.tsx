import { useMemo, useState } from 'react';
import { getNetworkInterfaces, getPrimaryNetwork } from '../api/network';
import NetworkPanel from '../components/network/NetworkPanel';
import { getNetworkScans, runAdvancedDiscovery, runDiscovery, type DiscoveryOptions } from '../api/discovery';
import { createMonitoringJob, upsertJob } from '../api/scheduler';
import DevicesTable from '../components/discovery/DevicesTable';
import DiscoveryScanResults from '../components/discovery/DiscoveryScanResults';
import DiscoveryForm, { type DiscoveryMode } from '../components/discovery/DiscoveryForm';
import IndeterminateProgress from '../components/ui/IndeterminateProgress';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import PageHeader from '../components/ui/PageHeader';
import useAsync from '../hooks/useAsync';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import type { DeviceRow } from '../types/discovery';
import { fromLiveResult, withVendors } from '../utils/discoveryRows';
import { describeError } from '../utils/errors';

export default function DiscoveryPage() {
  const scans = useAsync((signal) => getNetworkScans(20, signal), 'network-scans');
  const jobs = useMonitoringJobs();
  const primary = useAsync((signal) => getPrimaryNetwork(signal), 'network-primary');
  const interfaces = useAsync((signal) => getNetworkInterfaces(signal), 'network-interfaces');
  const [selectedScan, setSelectedScan] = useState<number | null>(null);
  const [running, setRunning] = useState<{ mode: DiscoveryMode; startedAt: number } | null>(null);
  // Rows of the last run, and the newest stored scan id before it started.
  const [lastRun, setLastRun] = useState<{ rows: DeviceRow[]; previousScanId: number | null } | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [adding, setAdding] = useState<string | null>(null);

  const scanList = scans.state.status === 'success' ? scans.state.data : [];
  const monitored = useMemo(() => new Set(jobs.state.status === 'success' ? jobs.state.data.map((job) => job.ip_address) : []), [jobs.state]);

  async function run(mode: DiscoveryMode, options: DiscoveryOptions) {
    setRunning({ mode, startedAt: Date.now() });
    setMessage(null);
    setLastRun(null);
    const previousScanId = scanList[0]?.id ?? null;
    try {
      const result = mode === 'advanced' ? await runAdvancedDiscovery(options) : await runDiscovery(options);
      setMessage({ tone: 'success', text: `Discovery finished: ${result.length} ${result.length === 1 ? 'device' : 'devices'} responded.` });
      // The stored scan carries the subnet and host details; show it once reloaded.
      setLastRun({ rows: fromLiveResult(result), previousScanId });
      setSelectedScan(null);
      scans.refresh();
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, 'Discovery failed') });
    } finally {
      setRunning(null);
    }
  }

  async function startMonitoring(ip: string) {
    setAdding(ip);
    setMessage(null);
    try {
      const job = await createMonitoringJob(ip, 60);
      jobs.mutate((list) => upsertJob(list, job));
      setMessage({ tone: 'success', text: `Monitoring ${ip} every 60 s. Change it from the Monitoring page.` });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to monitor ${ip}`) });
    } finally {
      setAdding(null);
    }
  }

  // The scan created by the last run is the newest one that did not exist before it.
  const decorate = (rows: DeviceRow[], scanId: number) =>
    lastRun && scanId === scanList[0]?.id && scanId !== lastRun.previousScanId ? withVendors(rows, lastRun.rows) : rows;
  // Show the raw response only if the stored history could not be read.
  const fallback = scans.state.status === 'error' ? lastRun?.rows ?? null : null;
  const monitor = { monitored, adding, onMonitor: startMonitoring };
  const primaryNet = primary.state.status === 'success' ? primary.state.data : null;
  const reloadNetwork = () => { primary.reload(); interfaces.reload(); };

  return (
    <>
      <PageHeader title="Discovery" description="Find devices on the network the backend is connected to. Found devices are registered as hosts." />
      <section aria-label="Network information" className="mt-6">
        <NetworkPanel primary={primary.state} interfaces={interfaces.state} onRetry={reloadNetwork} />
      </section>
      <div className="mt-6 space-y-3">
        <DiscoveryForm running={running !== null} onRun={run} subnet={primaryNet?.subnet ?? null} />
        {running && <IndeterminateProgress startedAt={running.startedAt}
          label={running.mode === 'advanced' ? 'Advanced discovery running (ICMP → ARP → TCP)…' : 'ICMP discovery running…'} />}
        <InlineMessage message={message} />
      </div>

      <section aria-labelledby="results-title" className="mt-8">
        <h2 id="results-title" className="mb-2 text-lg font-semibold">Results</h2>
        {fallback
          ? <DevicesTable rows={fallback} monitor={monitor} />
          : <DiscoveryScanResults scans={scans} selected={selectedScan} onSelect={setSelectedScan} decorate={decorate} monitor={monitor} />}
      </section>
    </>
  );
}
