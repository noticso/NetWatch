import { LineChart, Pause, Pencil, Play, Trash2, Zap } from 'lucide-react';
import type { HostOverview } from '../../api/hostOverview';
import type { MonitoringJob } from '../../types/scheduler';
import Button from '../ui/Button';
import StatusBadge from '../ui/StatusBadge';
import { formatDateTime, formatInterval, formatMs, formatPercent, formatRelative } from '../../utils/format';
import { reachabilityDisplay, severityDisplay } from '../../utils/hostStatus';
import { jobLabel, jobStatusDisplay } from '../../utils/jobs';

export interface MonitoredTarget { job: MonitoringJob; overview: HostOverview | null }
export type JobAction = 'interval' | 'toggle' | 'delete';

interface Props {
  rows: MonitoredTarget[];
  selectedHostId: number | null;
  checking: string | null;
  /** IP of the job whose pause/resume request is in flight. */
  toggling: string | null;
  onSelect: (hostId: number) => void;
  onCheck: (ipAddress: string) => void;
  onAction: (action: JobAction, job: MonitoringJob) => void;
}

const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3 whitespace-nowrap';

export default function MonitoredTargetsTable({ rows, selectedHostId, checking, toggling, onSelect, onCheck, onAction }: Props) {
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Monitoring jobs of the backend scheduler</caption>
        <thead className="border-b border-border text-muted">
          <tr>
            <th scope="col" className={th}>Target</th><th scope="col" className={th}>Job</th><th scope="col" className={th}>Every</th>
            <th scope="col" className={th}>Last run</th><th scope="col" className={th}>Next run</th>
            <th scope="col" className={th}>Reachability</th><th scope="col" className={th}>Alerts</th>
            <th scope="col" className={th}>Avg latency</th><th scope="col" className={th}>Loss</th>
            <th scope="col" className={th}><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map(({ job, overview }) => {
            const latest = overview?.latest ?? null;
            const reach = reachabilityDisplay[overview?.host.reachability ?? 'UNKNOWN'];
            const selected = job.host_id === selectedHostId;
            const label = jobLabel(job);
            return (
              <tr key={job.ip_address} className={selected ? 'bg-primary/5' : 'hover:bg-background/50'}>
                <td className={`${td} font-mono`}>
                  {label}
                  {job.hostname !== null && <span className="ml-2 text-xs text-muted">{job.ip_address}</span>}
                </td>
                <td className={td}><StatusBadge {...jobStatusDisplay(job)} /></td>
                <td className={`${td} font-mono`}>{formatInterval(job.interval)}</td>
                <td className={`${td} text-muted`}>
                  {job.last_run_time
                    ? <time dateTime={job.last_run_time} title={formatDateTime(job.last_run_time)}>{formatRelative(job.last_run_time)}</time>
                    : 'Never executed'}
                </td>
                <td className={`${td} text-muted`}>{job.next_run_time ? <time dateTime={job.next_run_time}>{formatDateTime(job.next_run_time)}</time> : '—'}</td>
                <td className={td}><StatusBadge tone={reach.tone} label={reach.label} /></td>
                <td className={td}>{overview?.host.severity ? <StatusBadge {...severityDisplay[overview.host.severity]} /> : <span className="text-muted">None</span>}</td>
                <td className={`${td} font-mono tabular-nums`}>{formatMs(latest?.rtt_avg)}</td>
                <td className={`${td} font-mono tabular-nums`}>{latest ? formatPercent(latest.packet_loss) : '—'}</td>
                <td className={`${td} text-right`}>
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" className="px-2" aria-label={`Show chart for ${label}`} title="Show chart" aria-pressed={selected}
                      onClick={() => onSelect(job.host_id)} icon={<LineChart size={16} aria-hidden="true" />} />
                    <Button variant="ghost" className="px-2" aria-label={`Check ${label} now`} title="Check now" loading={checking === job.ip_address}
                      disabled={checking !== null} onClick={() => onCheck(job.ip_address)} icon={<Zap size={16} aria-hidden="true" />} />
                    <Button variant="ghost" className="px-2" aria-label={`Edit interval of ${label}`} title="Edit interval"
                      onClick={() => onAction('interval', job)} icon={<Pencil size={16} aria-hidden="true" />} />
                    <Button variant="ghost" className="px-2" aria-label={`${job.paused ? 'Resume' : 'Pause'} monitoring ${label}`} title={job.paused ? 'Resume' : 'Pause'}
                      loading={toggling === job.ip_address} disabled={toggling !== null} onClick={() => onAction('toggle', job)}
                      icon={job.paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />} />
                    <Button variant="ghost" className="px-2 hover:text-critical" aria-label={`Delete monitoring job of ${label}`} title="Delete job"
                      onClick={() => onAction('delete', job)} icon={<Trash2 size={16} aria-hidden="true" />} />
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
