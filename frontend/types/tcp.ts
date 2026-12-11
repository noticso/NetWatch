/** One port of POST /tcp/scan. `service` is the conventional name for the port, not a detection. */
export interface TCPPortResult { port: number; status: string; service: string | null; banner: string | null }
export interface TCPScanResponse { host: string; ports: TCPPortResult[] }

/** Display row shared by fresh scans and stored history (which has no service name yet). */
export interface PortRow { port: number; status: string; service: string | null; banner: string | null }
