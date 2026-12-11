import type { Host } from '../types/host';
import type { AlertHistoryEntry } from '../types/alert';
import type { ICMPMeasurement, TCPScan, TCPScanResult } from '../types/history';
import { getHost } from './hosts.ts';
import { getAlertHistory } from './alerts.ts';
import { getICMPHistory, getTCPScanResults, getTCPScans } from './history.ts';

export interface HostDetail {
  host: Host;
  /** Newest first. */
  measurements: ICMPMeasurement[];
  alertHistory: AlertHistoryEntry[];
  latestScan: { scan: TCPScan; results: TCPScanResult[] } | null;
}

export async function getHostDetail(ipAddress: string, signal?: AbortSignal): Promise<HostDetail> {
  const host = await getHost(ipAddress, signal);
  const [measurements, alertHistory, scans] = await Promise.all([
    getICMPHistory(host.id, 100, signal),
    getAlertHistory(host.id, 50, signal),
    getTCPScans(host.id, 1, signal),
  ]);
  const latestScan = scans[0] ? { scan: scans[0], results: await getTCPScanResults(scans[0].id, signal) } : null;
  return { host, measurements, alertHistory, latestScan };
}
