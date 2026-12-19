import { Check, Plus } from 'lucide-react';
import { Link } from 'react-router';
import Button from '../ui/Button';
import StatusBadge from '../ui/StatusBadge';
import type { DeviceRow } from '../../types/discovery';
import { formatMs } from '../../utils/format';

export interface MonitorProps {
  monitored: Set<string>;
  adding: string | null;
  onMonitor: (ip: string) => void;
}

interface Props {
  rows: DeviceRow[];
  /** Omit for a read-only table (no Monitoring column). */
  monitor?: MonitorProps;
}

const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3 whitespace-nowrap';

export default function DevicesTable({ rows, monitor }: Props) {
  // Columns appear only when the backend returned that field for at least one device.
  const showHostname = rows.some((row) => row.hostname);
  const showMac = rows.some((row) => row.mac);
  const showVendor = rows.some((row) => row.vendor);
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Devices found by network discovery</caption>
        <thead className="border-b border-border text-muted">
          <tr>
            <th scope="col" className={th}>IP address</th>
            {showHostname && <th scope="col" className={th}>Hostname</th>}
            {showMac && <th scope="col" className={th}>MAC address</th>}
            {showVendor && <th scope="col" className={th}>Vendor</th>}
            <th scope="col" className={th}>Found via</th>
            <th scope="col" className={th}>Response time</th>
            {monitor && <th scope="col" className={`${th} text-right`}>Monitoring</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row) => {
            const isMonitored = monitor ? monitor.monitored.has(row.ip) || (row.hostname !== null && monitor.monitored.has(row.hostname)) : false;
            return (
              <tr key={row.ip} className="hover:bg-background/50">
                <td className={`${td} font-mono`}>{row.hostId ? <Link to={`/hosts/${row.ip}`} className="hover:text-primary hover:underline">{row.ip}</Link> : row.ip}</td>
                {showHostname && <td className={td}>{row.hostname ?? <span className="text-muted">—</span>}</td>}
                {showMac && <td className={`${td} font-mono uppercase`}>{row.mac ?? <span className="text-muted normal-case">—</span>}</td>}
                {showVendor && <td className={td}>{row.vendor ?? <span className="text-muted">—</span>}</td>}
                <td className={td}>{row.method ? <StatusBadge tone="info" label={row.method} /> : '—'}</td>
                <td className={`${td} font-mono tabular-nums`}>{formatMs(row.rtt)}</td>
                {monitor && <td className={`${td} text-right`}>
                  {isMonitored
                    ? <span className="inline-flex items-center gap-1 text-xs text-success"><Check size={14} aria-hidden="true" />Monitored</span>
                    : <Button variant="ghost" className="min-h-9 px-2 text-xs" icon={<Plus size={14} aria-hidden="true" />} loading={monitor.adding === row.ip}
                        disabled={monitor.adding !== null} onClick={() => monitor.onMonitor(row.ip)} aria-label={`Start monitoring ${row.ip}`}>Monitor</Button>}
                </td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
