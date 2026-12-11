import type { ReactNode } from 'react';

interface MetricCardProps {
  label: string;
  /** null means the backend did not provide the value; it is never invented. */
  value: ReactNode | null;
  hint?: string;
  icon?: ReactNode;
}

export default function MetricCard({ label, value, hint, icon }: MetricCardProps) {
  return (
    <div className="rounded-lg border border-border bg-surface p-5">
      <div className="flex items-center justify-between gap-2 text-sm text-muted">
        <span>{label}</span>
        {icon && <span aria-hidden="true">{icon}</span>}
      </div>
      <p className="mt-3 font-mono text-2xl font-semibold tabular-nums">
        {value ?? <span className="text-base font-normal text-muted">No data</span>}
      </p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}
