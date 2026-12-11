import { LineChart, Square, Zap } from 'lucide-react';
import type { HostOverview } from '../../api/hostOverview';
import type { MonitoringJob } from '../../types/scheduler';
import Button from '../ui/Button';
import StatusBadge from '../ui/StatusBadge';
import { formatDateTime, formatMs, formatPercent, formatRelative } from '../../utils/format';
import { reachabilityDisplay, severityDisplay } from '../../utils/hostStatus';

export interface MonitoredTarget { job: MonitoringJob; overview: HostOverview | null }

interface Props {
  rows: MonitoredTarget[];
  selectedHostId: number | null;
  checking: string | null;
  onSelect: (hostId: number) => void;
  onCheck: (target: string) => void;
  onStop: (job: MonitoringJob) => void;
}

function formatInterval(seconds: number) {
  if (seconds % 3600 === 0) return `${seconds / 3600} h`;
  if (seconds % 60 === 0) return `${seconds / 60} min`;
  return `${seconds} s`;
}

const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3 whitespace-nowrap';

export default function MonitoredTargetsTable({ rows, selectedHostId, checking, onSelect, onCheck, onStop }: Props) {
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Targets monitored by the backend scheduler</caption>
        <thead className="border-b border-border text-muted">
          <tr>
            <th scope="col" className={th}>Target</th><th scope="col" className={th}>Reachability</th><th scope="col" className={th}>Alerts</th>
            <th scope="col" className={th}>Avg latency</th><th scope="col" className={th}>Loss</th><th scope="col" className={th}>Last result</th>
            <th scope="col" className={th}>Every</th><th scope="col" className={th}>Next run</th>
            <th scope="col" className={th}><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map(({ job, overview }) => {
            const latest = overview?.latest ?? null;
            const reach = reachabilityDisplay[overview?.host.reachability ?? 'UNKNOWN'];
            const selected = overview !== null && overview.host.id === selectedHostId;
            return (
              <tr key={job.id} className={selected ? 'bg-primary/5' : 'hover:bg-background/50'}>
                <td className={`${td} font-mono`}>
                  {job.hostname}
                  {overview && overview.host.ip_address !== job.hostname && <span className="ml-2 text-xs text-muted">{overview.host.ip_address}</span>}
                </td>
                <td className={td}><StatusBadge tone={reach.tone} label={reach.label} /></td>
                <td className={td}>{overview?.host.severity ? <StatusBadge {...severityDisplay[overview.host.severity]} /> : <span className="text-muted">None</span>}</td>
                <td className={`${td} font-mono tabular-nums`}>{formatMs(latest?.rtt_avg)}</td>
                <td className={`${td} font-mono tabular-nums`}>{latest ? formatPercent(latest.packet_loss) : '—'}</td>
                <td className={`${td} text-muted`}>{latest ? <time dateTime={latest.timestamp} title={formatDateTime(latest.timestamp)}>{formatRelative(latest.timestamp)}</time> : 'Waiting for first run'}</td>
                <td className={td}>{formatInterval(job.interval)}</td>
                <td className={`${td} text-muted`}>{job.next_run_time ? formatDateTime(job.next_run_time) : '—'}</td>
                <td className={`${td} text-right`}>
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" className="px-2" aria-label={`Show chart for ${job.hostname}`} title="Show chart" disabled={!overview} aria-pressed={selected}
                      onClick={() => overview && onSelect(overview.host.id)} icon={<LineChart size={16} aria-hidden="true" />} />
                    <Button variant="ghost" className="px-2" aria-label={`Check ${job.hostname} now`} title="Check now" loading={checking === job.hostname}
                      disabled={checking !== null} onClick={() => onCheck(job.hostname)} icon={<Zap size={16} aria-hidden="true" />} />
                    <Button variant="ghost" className="px-2 hover:text-critical" aria-label={`Stop monitoring ${job.hostname}`} title="Stop monitoring"
                      onClick={() => onStop(job)} icon={<Square size={16} aria-hidden="true" />} />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
