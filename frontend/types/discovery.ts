export type DiscoveryMethod = 'ICMP' | 'ARP' | 'TCP';

/** POST /discovery/local response item. */
export interface DiscoveredHost { ip: string; rtt: number }

/** POST /discovery/local/advanced response item. */
export interface AdvancedDiscoveredHost { ip: string; mac: string | null; rtt: number | null; discovery_method: DiscoveryMethod }

/** GET /history/network item. */
export interface NetworkScan { id: number; timestamp: string; subnet: string; max_workers: number; timeout: number }

/** GET /history/network/{scan_id} item. */
export interface NetworkScanHost {
  host_id: number;
  ip_address: string;
  hostname: string | null;
  rtt: number | null;
  mac: string | null;
  discovery_method: DiscoveryMethod;
}

/**
 * Device row as displayed. Optional fields are shown only when the backend
 * provides them; vendor and interface will be added here once the backend
 * exposes them (never derived in the frontend).
 */
export interface DeviceRow {
  ip: string;
  hostId: number | null;
  hostname: string | null;
  mac: string | null;
  rtt: number | null;
  method: DiscoveryMethod | null;
}
