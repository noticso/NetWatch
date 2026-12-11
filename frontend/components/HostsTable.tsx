import type { Host } from '../types/host';

export default function HostsTable({ hosts }: { hosts: Host[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Registered network hosts</caption>
        <thead className="border-b border-border text-muted">
          <tr>
            <th scope="col" className="px-4 py-4 font-medium sm:px-6">IP address</th>
            <th scope="col" className="px-4 py-4 font-medium sm:px-6">Hostname</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {hosts.map((host) => (
            <tr key={host.id}>
              <td className="px-4 py-4 font-mono whitespace-nowrap sm:px-6">{host.ip_address}</td>
              <td className="px-4 py-4 break-all sm:px-6">
                {host.hostname || <span className="text-muted">Not available</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
