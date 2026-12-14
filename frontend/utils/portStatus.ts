import type { StatusTone } from '../components/ui/StatusBadge';

export type PortState = 'open' | 'closed' | 'timeout' | 'unknown';

/** Backend statuses from netwatch/tcp.py. Anything else is shown verbatim. */
export function portStatusDisplay(status: string): { tone: StatusTone; label: string; hint: string } {
  switch (status.toLowerCase()) {
    case 'open': return { tone: 'success', label: 'Open', hint: 'The port accepted a TCP connection.' };
    case 'closed': return { tone: 'unknown', label: 'Closed', hint: 'The host refused the connection.' };
    case 'timeout': return { tone: 'warning', label: 'No response', hint: 'No answer before the timeout: filtered, or the host is unreachable.' };
    case 'unknown': return { tone: 'unknown', label: 'Not verifiable', hint: 'The backend could not determine the port state.' };
    default: return { tone: 'unknown', label: status, hint: 'Status reported by the backend.' };
  }
}

export function countByStatus(rows: { status: string }[]) {
  const counts = { open: 0, closed: 0, timeout: 0, unknown: 0, other: 0 };
  for (const { status } of rows) {
    const key = status.toLowerCase();
    if (key === 'open' || key === 'closed' || key === 'timeout' || key === 'unknown') counts[key]++; else counts.other++;
  }
  return counts;
}

/**
 * Service column text. null means not applicable (port not open); the backend's
 * literal "unknown" means open but without a conventional name.
 */
export function serviceDisplay(service: string | null): { label: string; known: boolean } {
  if (service === null) return { label: '—', known: false };
  if (service.toLowerCase() === 'unknown') return { label: 'Unknown', known: false };
  return { label: service, known: true };
}
