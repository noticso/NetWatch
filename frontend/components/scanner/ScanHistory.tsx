import { useState } from 'react';
import { History } from 'lucide-react';
import { getTCPScanResults, getTCPScans } from '../../api/history';
import type { HostOverview } from '../../api/hostOverview';
import useAsync from '../../hooks/useAsync';
import { formatDateTime } from '../../utils/format';
import { EmptyState, ErrorState, LoadingState } from '../ui/StateViews';
import PortResultsTable from './PortResultsTable';

// The backend currently supports only a `limit`; filters and paging will plug in here.
const HISTORY_LIMIT = 20;
const field = 'min-h-11 rounded-md border border-border bg-surface px-3 text-sm focus-visible:border-primary focus-visible:outline-none';

function ScanResults({ scanId }: { scanId: number }) {
  const { state, reload } = useAsync((signal) => getTCPScanResults(scanId, signal), `tcp-results:${scanId}`);
  if (state.status === 'loading') return <LoadingState label="Loading scan results…" />;
  if (state.status === 'error') return <ErrorState title="Unable to load scan results" onRetry={reload} />;
  if (state.data.length === 0) return <EmptyState title="This scan stored no port results" />;
  return <PortResultsTable rows={state.data.map((row) => ({ ...row, service: null }))} serviceAvailable={false} />;
}

export default function ScanHistory({ hosts, revision, focusTarget }: { hosts: HostOverview[]; revision: number; focusTarget: string | null }) {
  const [hostId, setHostId] = useState<number | null>(null);
  const [scanId, setScanId] = useState<number | null>(null);
  const focused = hosts.find(({ host }) => host.ip_address === focusTarget || host.hostname === focusTarget)?.host.id;
  const current = hostId ?? focused ?? hosts[0]?.host.id ?? null;
  const scans = useAsync((signal) => (current === null ? Promise.resolve([]) : getTCPScans(current, HISTORY_LIMIT, signal)), `tcp-scans:${current}:${revision}`);
  const list = scans.state.status === 'success' ? scans.state.data : [];
  const selected = scanId !== null && list.some((scan) => scan.id === scanId) ? scanId : list[0]?.id ?? null;

  return (
    <section aria-labelledby="history-title" className="mt-10">
      <h2 id="history-title" className="mb-4 text-lg font-semibold">Previous scans</h2>
      {hosts.length === 0 ? <EmptyState icon={<History size={24} />} title="No registered hosts" description="Scanned hosts appear here after their first scan." /> : (
        <>
          <div className="mb-4 flex flex-wrap gap-3">
            <label><span className="sr-only">Host</span>
              <select value={current ?? ''} onChange={(e) => { setHostId(Number(e.target.value)); setScanId(null); }} className={`${field} font-mono`}>
                {hosts.map(({ host }) => <option key={host.id} value={host.id}>{host.ip_address}{host.hostname && host.hostname !== host.ip_address ? ` (${host.hostname})` : ''}</option>)}
              </select>
            </label>
            {list.length > 0 && (
              <label><span className="sr-only">Scan</span>
                <select value={selected ?? ''} onChange={(e) => setScanId(Number(e.target.value))} className={field}>
                  {list.map((scan) => <option key={scan.id} value={scan.id}>{formatDateTime(scan.timestamp)} · timeout {scan.timeout}s</option>)}
                </select>
              </label>
            )}
          </div>
          {scans.state.status === 'loading' && <LoadingState label="Loading scan history…" />}
          {scans.state.status === 'error' && <ErrorState title="Unable to load scan history" onRetry={scans.reload} />}
          {scans.state.status === 'success' && (selected === null
            ? <EmptyState title="No port scans for this host" />
            : <>
                {list.length === HISTORY_LIMIT && <p className="mb-2 text-xs text-muted">Showing the latest {HISTORY_LIMIT} scans.</p>}
                <ScanResults key={selected} scanId={selected} />
              </>)}
        </>
      )}
    </section>
  );
}
