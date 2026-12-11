import { useMemo, useState } from 'react';
import StatusBadge from '../ui/StatusBadge';
import type { PortRow } from '../../types/tcp';
import { countByStatus, portStatusDisplay, serviceName } from '../../utils/portStatus';

const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3';

interface Props {
  rows: PortRow[];
  /** False for stored history, which does not record service names yet. */
  serviceAvailable: boolean;
}

export default function PortResultsTable({ rows, serviceAvailable }: Props) {
  const [onlyOpen, setOnlyOpen] = useState(false);
  const counts = countByStatus(rows);
  const visible = useMemo(() => [...rows].filter((row) => !onlyOpen || row.status.toLowerCase() === 'open').sort((a, b) => a.port - b.port), [rows, onlyOpen]);

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
        <span><span className="font-mono text-success">{counts.open}</span> open</span>
        <span><span className="font-mono text-muted">{counts.closed}</span> closed</span>
        <span><span className="font-mono text-warning">{counts.timeout}</span> no response</span>
        {counts.unknown > 0 && <span><span className="font-mono text-muted">{counts.unknown}</span> not verifiable</span>}
        {counts.other > 0 && <span><span className="font-mono">{counts.other}</span> other</span>}
        <label className="ml-auto inline-flex items-center gap-2 text-muted">
          <input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} className="size-4 accent-[var(--color-primary)]" />
          Only open ports
        </label>
      </div>
      {visible.length === 0 ? (
        <p role="status" className="rounded-lg border border-border bg-surface p-6 text-sm text-muted">No open ports in this scan.</p>
      ) : (
        <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">TCP port scan results</caption>
            <thead className="border-b border-border text-muted">
              <tr><th scope="col" className={th}>Port</th><th scope="col" className={th}>Protocol</th><th scope="col" className={th}>Status</th><th scope="col" className={th}>Service</th><th scope="col" className={th}>Banner</th></tr>
            </thead>
            <tbody className="divide-y divide-border">
              {visible.map((row) => {
                const status = portStatusDisplay(row.status);
                return (
                  <tr key={row.port}>
                    <td className={`${td} font-mono tabular-nums`}>{row.port}</td>
                    <td className={td}>TCP</td>
                    <td className={td} title={status.hint}><StatusBadge tone={status.tone} label={status.label} /></td>
                    <td className={`${td} whitespace-nowrap`}>
                      {serviceAvailable ? (serviceName(row.service) ?? <span className="text-muted">Unknown</span>) : <span className="text-muted" title="Service names are not stored in scan history yet.">Not recorded</span>}
                    </td>
                    <td className={`${td} max-w-md truncate font-mono text-xs text-muted`} title={row.banner ?? undefined}>{row.banner ?? '—'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {serviceAvailable && <p className="mt-2 text-xs text-muted">Service names are the conventional assignment for each port and do not prove which software is running. An open port is not a vulnerability by itself.</p>}
    </>
  );
}
