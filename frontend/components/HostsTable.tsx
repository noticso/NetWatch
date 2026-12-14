import { ArrowDown, ArrowUp, ChevronRight } from 'lucide-react';
import { Link } from 'react-router';
import type { HostOverview } from '../api/hostOverview';
import StatusBadge from './ui/StatusBadge';
import { reachabilityDisplay, severityDisplay } from '../utils/hostStatus';
import { formatDateTime, formatMs, formatPercent, formatRelative } from '../utils/format';
import type { HostQuery, HostSortKey } from '../utils/hostFilters';
import type { MonitoringJob } from '../types/scheduler';
import { formatInterval } from '../utils/format';
import { jobStatusDisplay } from '../utils/jobs';

const columns: { key: HostSortKey; label: string }[] = [
  { key: 'ip', label: 'IP address' },
  { key: 'hostname', label: 'Hostname' },
  { key: 'reachability', label: 'Reachability' },
  { key: 'severity', label: 'Alerts' },
  { key: 'latency', label: 'Avg latency' },
  { key: 'loss', label: 'Packet loss' },
  { key: 'checked', label: 'Last check' },
];

interface Props {
  items: HostOverview[];
  sort: Pick<HostQuery, 'sort' | 'direction'>;
  onSort: (key: HostSortKey) => void;
  /** Jobs by host id; null while the scheduler cannot be read. */
  jobs: Map<number, MonitoringJob> | null;
}

export default function HostsTable({ items, sort, onSort, jobs }: Props) {
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Registered network hosts</caption>
        <thead className="border-b border-border text-muted">
          <tr>
            {columns.map(({ key, label }) => {
              const active = sort.sort === key;
              return (
                <th key={key} scope="col" aria-sort={active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'} className="px-4 py-3 font-medium whitespace-nowrap sm:px-6">
                  <button type="button" onClick={() => onSort(key)} className={`inline-flex items-center gap-1 rounded hover:text-foreground ${active ? 'text-foreground' : ''}`}>
                    {label}
                    {active && (sort.direction === 'asc' ? <ArrowUp size={14} aria-hidden="true" /> : <ArrowDown size={14} aria-hidden="true" />)}
                  </button>
                </th>
              );
            })}
            <th scope="col" className="px-4 py-3 font-medium whitespace-nowrap sm:px-6">Monitoring</th>
            <th scope="col" className="px-4 py-3 sm:px-6"><span className="sr-only">Details</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {items.map(({ host, latest }) => {
            const display = reachabilityDisplay[host.reachability];
            const { severity } = host;
            return (
              <tr key={host.id} className="hover:bg-background/50">
                <td className="px-4 py-3 font-mono whitespace-nowrap sm:px-6">{host.ip_address}</td>
                <td className="max-w-64 truncate px-4 py-3 whitespace-nowrap sm:px-6" title={host.hostname ?? undefined}>{host.hostname || <span className="text-muted">Not available</span>}</td>
                <td className="px-4 py-3 sm:px-6"><StatusBadge tone={display.tone} label={display.label} /></td>
                <td className="px-4 py-3 sm:px-6">
                  {severity
                    ? <StatusBadge tone={severityDisplay[severity].tone} label={severityDisplay[severity].label} />
                    : <span className="text-muted">None</span>}
                </td>
                <td className="px-4 py-3 font-mono whitespace-nowrap tabular-nums sm:px-6">{formatMs(latest?.rtt_avg)}</td>
                <td className="px-4 py-3 font-mono whitespace-nowrap tabular-nums sm:px-6">{latest ? formatPercent(latest.packet_loss) : '—'}</td>
                <td className="px-4 py-3 whitespace-nowrap text-muted sm:px-6">
                  {latest ? <time dateTime={latest.timestamp} title={formatDateTime(latest.timestamp)}>{formatRelative(latest.timestamp)}</time> : 'Never'}
                </td>
                <td className="px-4 py-3 whitespace-nowrap sm:px-6">
                  {jobs === null ? <span className="text-muted">—</span> : (() => {
                    const job = jobs.get(host.id);
                    return job
                      ? <span className="inline-flex items-center gap-2"><StatusBadge {...jobStatusDisplay(job)} /><span className="font-mono text-xs text-muted">{formatInterval(job.interval)}</span></span>
                      : <span className="text-muted">Not scheduled</span>;
                  })()}
                </td>
                <td className="px-4 py-3 text-right sm:px-6">
                  <Link to={`/hosts/${host.ip_address}`} aria-label={`Details for ${host.ip_address}`} className="inline-flex size-9 items-center justify-center rounded-md text-muted hover:bg-background hover:text-foreground">
                    <ChevronRight size={18} aria-hidden="true" />
                  </Link>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
