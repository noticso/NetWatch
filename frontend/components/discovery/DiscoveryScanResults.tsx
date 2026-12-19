import { Network, Radar } from 'lucide-react';
import { getNetworkScanHosts } from '../../api/discovery';
import useAsync, { type AsyncState } from '../../hooks/useAsync';
import type { DeviceRow, NetworkScan } from '../../types/discovery';
import { fromScanHosts } from '../../utils/discoveryRows';
import { formatDateTime } from '../../utils/format';
import { filterField } from '../ui/fieldStyles';
import { EmptyState, ErrorState, LoadingState } from '../ui/StateViews';
import DevicesTable, { type MonitorProps } from './DevicesTable';

interface Props {
  scans: { state: AsyncState<NetworkScan[]>; reload: () => void };
  /** Selected scan id; null follows the newest scan. */
  selected: number | null;
  onSelect: (scanId: number) => void;
  /** Lets the Discovery page add data only its last run returned (vendors). */
  decorate?: (rows: DeviceRow[], scanId: number) => DeviceRow[];
  /** Monitoring shortcut; omitted in read-only views. */
  monitor?: MonitorProps;
}

/** Stored discovery scans: scan picker plus the devices of the chosen scan (one request per selected scan). */
export default function DiscoveryScanResults({ scans, selected, onSelect, decorate, monitor }: Props) {
  const list = scans.state.status === 'success' ? scans.state.data : [];
  const scanId = selected !== null && list.some((item) => item.id === selected) ? selected : list[0]?.id ?? null;
  const scan = list.find((item) => item.id === scanId) ?? null;
  const devices = useAsync(async (signal) => (scanId === null ? [] : fromScanHosts(await getNetworkScanHosts(scanId, signal))), `scan:${scanId}`);
  const stored = devices.state.status === 'success' ? devices.state.data : null;
  const rows = stored && scanId !== null && decorate ? decorate(stored, scanId) : stored;

  return (
    <>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        {scan
          ? <p className="text-sm text-muted">Subnet <span className="font-mono text-foreground">{scan.subnet}</span> · {formatDateTime(scan.timestamp)} · timeout {scan.timeout}s · {scan.max_workers} workers</p>
          : <span />}
        {list.length > 1 && (
          <label className="text-sm"><span className="sr-only">Show a previous scan</span>
            <select value={scanId ?? ''} onChange={(e) => onSelect(Number(e.target.value))} className={filterField}>
              {list.map((item) => <option key={item.id} value={item.id}>{formatDateTime(item.timestamp)} · {item.subnet}</option>)}
            </select>
          </label>
        )}
      </div>
      {scans.state.status === 'loading' && <LoadingState label="Loading discovery history…" />}
      {scans.state.status === 'error' && <ErrorState error={scans.state.error} title="Unable to load discovery history" onRetry={scans.reload} />}
      {scans.state.status === 'success' && (list.length === 0
        ? <EmptyState icon={<Radar size={24} />} title="No discovery has been run yet" description="Run a discovery from the Discovery page to find devices on the local network." />
        : <>
            {devices.state.status === 'loading' && <LoadingState label="Loading devices…" />}
            {devices.state.status === 'error' && <ErrorState error={devices.state.error} title="Unable to load the devices of this scan" onRetry={devices.reload} />}
            {rows && (rows.length === 0
              ? <EmptyState icon={<Network size={24} />} title="No devices responded" description="Try the advanced mode, which also uses ARP and TCP, or a longer timeout." />
              : <DevicesTable rows={rows} monitor={monitor} />)}
          </>)}
    </>
  );
}

