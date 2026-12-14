import type { ReactNode } from 'react';
import { Network } from 'lucide-react';
import StatusBadge from '../ui/StatusBadge';
import { ErrorState, LoadingState } from '../ui/StateViews';
import { formatLinkSpeed } from '../../api/network';
import type { NetworkInterface } from '../../types/network';
import type { AsyncState } from '../../hooks/useAsync';

interface Props {
  primary: AsyncState<NetworkInterface | null>;
  interfaces: AsyncState<NetworkInterface[]>;
  onRetry: () => void;
}

const unavailable = <span className="text-muted">Not available</span>;
const th = 'px-4 py-3 font-medium whitespace-nowrap';
const td = 'px-4 py-3 whitespace-nowrap';

function Field({ label, children, mono = true }: { label: string; children: ReactNode; mono?: boolean }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={`mt-0.5 text-sm ${mono ? 'font-mono' : ''}`}>{children}</dd>
    </div>
  );
}

export default function NetworkPanel({ primary, interfaces, onRetry }: Props) {
  if (primary.status === 'loading' || interfaces.status === 'loading') return <LoadingState label="Loading network information…" />;
  if (primary.status === 'error') return <ErrorState error={primary.error} title="Unable to load the primary network" onRetry={onRetry} />;
  const net = primary.data;
  const list = interfaces.status === 'success' ? interfaces.data : null;

  return (
    <div className="space-y-3">
      <div className="rounded-lg border border-border bg-surface p-5">
        <div className="flex flex-wrap items-center gap-2">
          <Network size={18} className="text-primary" aria-hidden="true" />
          <h2 className="font-medium">Primary network</h2>
          {net && <StatusBadge tone="info" label={net.name} />}
        </div>
        {net ? (
          <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Field label="Subnet">{net.subnet}</Field>
            <Field label="Backend address">{net.ip_address}</Field>
            <Field label="Netmask">{net.netmask}</Field>
            <Field label="MAC address">{net.mac_address ? <span className="uppercase">{net.mac_address}</span> : unavailable}</Field>
            <Field label="Link speed" mono={false}>{formatLinkSpeed(net.speed) ?? unavailable}</Field>
            <Field label="MTU">{net.mtu}</Field>
          </dl>
        ) : (
          <p className="mt-2 text-sm text-warning">The backend could not detect a primary network, so discovery cannot run until it is connected to a LAN.</p>
        )}
      </div>

      {interfaces.status === 'error' && <ErrorState error={interfaces.error} title="Unable to load the network interfaces" onRetry={onRetry} />}
      {list && list.length > 0 && (
        <details className="rounded-lg border border-border bg-surface">
          <summary className="cursor-pointer px-5 py-3 text-sm font-medium">Network interfaces ({list.length})</summary>
          <div className="overflow-x-auto border-t border-border">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Active IPv4 network interfaces of the backend</caption>
              <thead className="border-b border-border text-muted">
                <tr>
                  <th scope="col" className={th}>Interface</th>
                  <th scope="col" className={th}>Address</th>
                  <th scope="col" className={th}>Subnet</th>
                  <th scope="col" className={th}>MAC address</th>
                  <th scope="col" className={th}>Speed</th>
                  <th scope="col" className={th}>MTU</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {list.map((item) => (
                  <tr key={`${item.name}-${item.ip_address}`}>
                    <td className={td}>
                      <span className="mr-2">{item.name}</span>
                      {net && net.name === item.name && net.ip_address === item.ip_address && <StatusBadge tone="running" label="Primary" />}
                    </td>
                    <td className={`${td} font-mono`}>{item.ip_address}</td>
                    <td className={`${td} font-mono`}>{item.subnet}</td>
                    <td className={`${td} font-mono uppercase`}>{item.mac_address ?? <span className="normal-case text-muted">—</span>}</td>
                    <td className={td}>{formatLinkSpeed(item.speed) ?? <span className="text-muted">—</span>}</td>
                    <td className={`${td} font-mono tabular-nums`}>{item.mtu}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </div>
  );
}
