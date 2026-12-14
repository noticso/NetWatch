/** GET /network/interfaces item and GET /network/primary response. */
export interface NetworkInterface {
  name: string;
  ip_address: string;
  netmask: string;
  subnet: string;
  mac_address: string | null;
  /** Link speed in Mbps; 0 means the OS did not report it. */
  speed: number;
  mtu: number;
}
