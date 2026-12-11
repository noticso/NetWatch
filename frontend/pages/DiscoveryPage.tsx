import { filterField } from '../components/ui/fieldStyles';
import { useMemo, useState } from 'react';
import { Network, Radar } from 'lucide-react';
import { getNetworkScanHosts, getNetworkScans, runAdvancedDiscovery, runDiscovery, type DiscoveryOptions } from '../api/discovery';
import { createMonitoringJob } from '../api/scheduler';
import DevicesTable from '../components/discovery/DevicesTable';
import DiscoveryForm, { type DiscoveryMode } from '../components/discovery/DiscoveryForm';
import IndeterminateProgress from '../components/ui/IndeterminateProgress';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import type { DeviceRow } from '../types/discovery';
import { fromLiveResult, fromScanHosts } from '../utils/discoveryRows';
import { describeError } from '../utils/errors';
import { formatDateTime } from '../utils/format';

const field = filterField;

export default function DiscoveryPage() {
  const scans = useAsync((signal) => getNetworkScans(20, signal), 'network-scans');
  const jobs = useMonitoringJobs();
  const [selectedScan, setSelectedScan] = useState<number | null>(null);
  const [running, setRunning] = useState<{ mode: DiscoveryMode; startedAt: number } | null>(null);
  const [fallback, setFallback] = useState<DeviceRow[] | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [adding, setAdding] = useState<string | null>(null);

  const scanList = scans.state.status === 'success' ? scans.state.data : [];
  const scanId = selectedScan ?? scanList[0]?.id ?? null;
  const scan = scanList.find((item) => item.id === scanId) ?? null;
  const devices = useAsync(async (signal) => (scanId === null ? [] : fromScanHosts(await getNetworkScanHosts(scanId, signal))), `scan:${scanId}`);

  const monitored = useMemo(() => new Set(jobs.state.status === 'success' ? jobs.state.data.map((job) => job.hostname) : []), [jobs.state]);

  async function run(mode: DiscoveryMode, options: DiscoveryOptions) {
    setRunning({ mode, startedAt: Date.now() });
    setMessage(null);
    setFallback(null);
    try {
      const result = mode === 'advanced' ? await runAdvancedDiscovery(options) : await runDiscovery(options);
      setMessage({ tone: 'success', text: `Discovery finished: ${result.length} ${result.length === 1 ? 'device' : 'devices'} responded.` });
      // The stored scan carries the subnet and host details; show it once reloaded.
      setFallback(fromLiveResult(result));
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
      jobs.mutate((list) => [...list.filter((item) => item.id !== job.id), job]);
      setMessage({ tone: 'success', text: `Monitoring ${ip} every 60 s. Change it from the Monitoring page.` });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Unable to monitor ${ip}`) });
    } finally {
      setAdding(null);
    }
  }

  // Prefer stored scan rows; use the raw response only if history could not be read.
  const rows = devices.state.status === 'success' ? devices.state.data : null;
  const showFallback = fallback !== null && (scans.state.status === 'error' || devices.state.status === 'error');

  return (
    <>
      <PageHeader title="Discovery" description="Find devices on the network the backend is connected to. Found devices are registered as hosts." />
      <div className="mt-6 space-y-3">
        <DiscoveryForm running={running !== null} onRun={run} />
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
