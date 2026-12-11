export type StatusTone = 'success' | 'warning' | 'critical' | 'unknown' | 'info' | 'running';

const tones: Record<StatusTone, string> = {
  success: 'border-success/40 bg-success/10 text-success',
  warning: 'border-warning/40 bg-warning/10 text-warning',
  critical: 'border-critical/40 bg-critical/10 text-critical',
  unknown: 'border-unknown/40 bg-unknown/10 text-unknown',
  info: 'border-info/40 bg-info/10 text-info',
  running: 'border-running/40 bg-running/10 text-running',
};

// The label is always shown as text, so status never depends on colour alone.
export default function StatusBadge({ tone, label }: { tone: StatusTone; label: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${tones[tone]}`}>
      <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />
      {label}
    </span>
  );
}
