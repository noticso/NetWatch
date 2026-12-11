import type { HostOverview } from '../api/hostOverview';
import { hostStatusOrder, type HostStatus } from './hostStatus.ts';

export type HostSortKey = 'ip' | 'hostname' | 'status' | 'latency' | 'loss' | 'checked';
export interface HostQuery { search: string; status: HostStatus | 'all'; sort: HostSortKey; direction: 'asc' | 'desc' }

function ipValue(ip: string): number {
  return ip.split('.').reduce((total, part) => total * 256 + (Number(part) || 0), 0);
}

// Missing values always sort last regardless of direction.
function compareNullable(a: number | string | null, b: number | string | null): number | null {
  if (a === null && b === null) return 0;
  if (a === null) return null;
  if (b === null) return null;
  return typeof a === 'number' && typeof b === 'number' ? a - b : String(a).localeCompare(String(b));
}

export function filterAndSortHosts(items: HostOverview[], query: HostQuery): HostOverview[] {
  const term = query.search.trim().toLowerCase();
  const filtered = items.filter(({ host, status }) =>
    (query.status === 'all' || status === query.status)
    && (!term || host.ip_address.includes(term) || (host.hostname ?? '').toLowerCase().includes(term)));
  const value = (item: HostOverview): number | string | null => {
    switch (query.sort) {
      case 'ip': return ipValue(item.host.ip_address);
      case 'hostname': return item.host.hostname?.toLowerCase() ?? null;
      case 'status': return hostStatusOrder[item.status];
      case 'latency': return item.latest?.rtt_avg ?? null;
      case 'loss': return item.latest?.packet_loss ?? null;
      case 'checked': return item.latest ? Date.parse(item.latest.timestamp) : null;
    }
  };
  const sign = query.direction === 'asc' ? 1 : -1;
  return [...filtered].sort((left, right) => {
    const a = value(left);
    const b = value(right);
    const result = compareNullable(a, b);
    if (result === null) return a === null ? 1 : -1;
    return result * sign || ipValue(left.host.ip_address) - ipValue(right.host.ip_address);
  });
}
