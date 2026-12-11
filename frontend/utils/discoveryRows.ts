import type { AdvancedDiscoveredHost, DeviceRow, DiscoveredHost, NetworkScanHost } from '../types/discovery';

const ipValue = (ip: string) => ip.split('.').reduce((total, part) => total * 256 + (Number(part) || 0), 0);
const byIp = (a: DeviceRow, b: DeviceRow) => ipValue(a.ip) - ipValue(b.ip);

/** Stored scan rows are the richest source (host id, hostname). */
export function fromScanHosts(items: NetworkScanHost[]): DeviceRow[] {
  return items.map((item) => ({ ip: item.ip_address, hostId: item.host_id, hostname: item.hostname, mac: item.mac, rtt: item.rtt, method: item.discovery_method })).sort(byIp);
}

/** Fallback for the immediate response when the stored scan can't be read. */
export function fromLiveResult(items: (DiscoveredHost | AdvancedDiscoveredHost)[]): DeviceRow[] {
  return items.map((item) => ({
    ip: item.ip, hostId: null, hostname: null, rtt: item.rtt,
    mac: 'mac' in item ? item.mac : null,
    method: 'discovery_method' in item ? item.discovery_method : 'ICMP',
  })).sort(byIp);
}
