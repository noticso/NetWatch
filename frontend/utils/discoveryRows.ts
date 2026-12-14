import type { AdvancedDiscoveredHost, DeviceRow, DiscoveredHost, NetworkScanHost } from '../types/discovery';

const ipValue = (ip: string) => ip.split('.').reduce((total, part) => total * 256 + (Number(part) || 0), 0);
const byIp = (a: DeviceRow, b: DeviceRow) => ipValue(a.ip) - ipValue(b.ip);

/** Stored scan rows are the richest source (host id, hostname). */
export function fromScanHosts(items: NetworkScanHost[]): DeviceRow[] {
  return items.map((item) => ({
    ip: item.ip_address, hostId: item.host_id, hostname: item.hostname, mac: item.mac, vendor: null, rtt: item.rtt, method: item.discovery_method,
  })).sort(byIp);
}

/** Rows straight from the discovery response (used when the stored scan can't be read). */
export function fromLiveResult(items: (DiscoveredHost | AdvancedDiscoveredHost)[]): DeviceRow[] {
  return items.map((item) => ({
    ip: item.ip, hostId: null, hostname: item.hostname ?? null, rtt: item.rtt,
    mac: 'mac' in item ? item.mac : null,
    vendor: 'vendor' in item ? item.vendor ?? null : null,
    method: 'discovery_method' in item ? item.discovery_method : 'ICMP',
  })).sort(byIp);
}

/**
 * Adds the vendors the backend returned for the run that produced this stored
 * scan. The history endpoint has no vendor, so only that run's rows get one.
 */
export function withVendors(rows: DeviceRow[], live: DeviceRow[]): DeviceRow[] {
  const vendors = new Map(live.filter((row) => row.vendor).map((row) => [row.ip, row.vendor]));
  if (vendors.size === 0) return rows;
  return rows.map((row) => (row.vendor ? row : { ...row, vendor: vendors.get(row.ip) ?? null }));
}
