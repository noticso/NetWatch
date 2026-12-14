export type DiscoveryMethod = 'ICMP' | 'ARP' | 'TCP';

/** POST /discovery/local response item. */
export interface DiscoveredHost { ip: string; rtt: number; hostname: string | null }

/** POST /discovery/local/advanced response item. */
export interface AdvancedDiscoveredHost {
  ip: string;
  mac: string | null;
  rtt: number | null;
  hostname: string | null;
  vendor: string | null;
  discovery_method: DiscoveryMethod;
}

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
 * Device row as displayed. Every field comes from the backend; nulls are shown
 * as unavailable. The vendor is only in the advanced discovery response (the
 * stored scan history does not carry it), so stored rows have vendor null.
 */
export interface DeviceRow {
  ip: string;
  hostId: number | null;
  hostname: string | null;
  mac: string | null;
  vendor: string | null;
  rtt: number | null;
  method: DiscoveryMethod | null;
}
