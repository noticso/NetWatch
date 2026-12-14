import { filterField } from '../components/ui/fieldStyles';
import { useMemo, useState } from 'react';
import { Network, Radar } from 'lucide-react';
import { getNetworkInterfaces, getPrimaryNetwork } from '../api/network';
import NetworkPanel from '../components/network/NetworkPanel';
import { getNetworkScanHosts, getNetworkScans, runAdvancedDiscovery, runDiscovery, type DiscoveryOptions } from '../api/discovery';
import { createMonitoringJob, upsertJob } from '../api/scheduler';
import DevicesTable from '../components/discovery/DevicesTable';
import DiscoveryForm, { type DiscoveryMode } from '../components/discovery/DiscoveryForm';
import IndeterminateProgress from '../components/ui/IndeterminateProgress';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import type { DeviceRow } from '../types/discovery';
import { fromLiveResult, fromScanHosts, withVendors } from '../utils/discoveryRows';
import { describeError } from '../utils/errors';
import { formatDateTime } from '../utils/format';

const field = filterField;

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
  const scanId = selectedScan ?? scanList[0]?.id ?? null;
  const scan = scanList.find((item) => item.id === scanId) ?? null;
  const devices = useAsync(async (signal) => (scanId === null ? [] : fromScanHosts(await getNetworkScanHosts(scanId, signal))), `scan:${scanId}`);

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

  async function monitor(ip: string) {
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

  // Prefer stored scan rows; use the raw response only if history could not be read.
  const fallback = lastRun?.rows ?? null;
  const showFallback = fallback !== null && (scans.state.status === 'error' || devices.state.status === 'error');
  // The scan created by the last run is the newest one that did not exist before it.
  const isLastRunScan = lastRun !== null && scanId !== null && scanId === scanList[0]?.id && scanId !== lastRun.previousScanId;
  const stored = devices.state.status === 'success' ? devices.state.data : null;
  const rows = stored && isLastRunScan ? withVendors(stored, lastRun.rows) : stored;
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
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="results-title" className="text-lg font-semibold">Results</h2>
            {scan && <p className="mt-1 text-sm text-muted">Subnet <span className="font-mono text-foreground">{scan.subnet}</span> · {formatDateTime(scan.timestamp)} · timeout {scan.timeout}s · {scan.max_workers} workers</p>}
          </div>
          {scanList.length > 1 && (
            <label className="text-sm"><span className="sr-only">Show a previous scan</span>
              <select value={scanId ?? ''} onChange={(e) => setSelectedScan(Number(e.target.value))} className={field}>
                {scanList.map((item) => <option key={item.id} value={item.id}>{formatDateTime(item.timestamp)} · {item.subnet}</option>)}
              </select>
            </label>
          )}
        </div>

        {showFallback && <DevicesTable rows={fallback} monitored={monitored} adding={adding} onMonitor={monitor} />}
        {!showFallback && scans.state.status === 'loading' && <LoadingState label="Loading discovery history…" />}
        {!showFallback && scans.state.status === 'error' && <ErrorState error={scans.state.error} title="Unable to load discovery history" onRetry={scans.reload} />}
        {!showFallback && scans.state.status === 'success' && (scanList.length === 0
          ? <EmptyState icon={<Radar size={24} />} title="No discovery has been run yet" description="Run a discovery to find devices on the local network." />
          : <>
              {devices.state.status === 'loading' && <LoadingState label="Loading devices…" />}
              {devices.state.status === 'error' && <ErrorState error={devices.state.error} title="Unable to load the devices of this scan" onRetry={devices.reload} />}
              {rows && (rows.length === 0
                ? <EmptyState icon={<Network size={24} />} title="No devices responded" description="Try the advanced mode, which also uses ARP and TCP, or a longer timeout." />
                : <DevicesTable rows={rows} monitored={monitored} adding={adding} onMonitor={monitor} />)}
            </>)}
      </section>
    </>
  );
}
