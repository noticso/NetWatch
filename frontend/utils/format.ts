const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'medium' });

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? '—' : dateTime.format(date);
}

export function formatRelative(iso: string, now = Date.now()): string {
  const seconds = Math.round((now - Date.parse(iso)) / 1000);
  if (!Number.isFinite(seconds)) return '—';
  if (seconds < 60) return 'just now';
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  return `${Math.floor(hours / 24)} d ago`;
}

export function formatMs(value: number | null | undefined): string {
  return value == null ? '—' : `${value.toFixed(value < 10 ? 2 : 1)} ms`;
}

export function formatPercent(value: number | null | undefined): string {
  return value == null ? '—' : `${Number.isInteger(value) ? value : value.toFixed(1)}%`;
}

const alertLabels: Record<string, string> = {
  HIGH_LATENCY: 'High latency',
  HIGH_PACKET_LOSS: 'High packet loss',
  HOST_UNREACHABLE: 'Host unreachable',
};

export function formatAlertType(type: string): string {
  return alertLabels[type] ?? type.toLowerCase().replaceAll('_', ' ');
}

/** Compact interval label: 90 → "90 s", 120 → "2 min", 7200 → "2 h". */
export function formatInterval(seconds: number): string {
  if (seconds % 3600 === 0) return `${seconds / 3600} h`;
  if (seconds % 60 === 0) return `${seconds / 60} min`;
  return `${seconds} s`;
}
