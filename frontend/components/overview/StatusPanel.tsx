import { Link } from 'react-router';
import StatusBadge, { type StatusTone } from '../ui/StatusBadge';

export interface StatusItem { label: string; tone: StatusTone; value: string; to?: string }

export default function StatusPanel({ title, items }: { title: string; items: StatusItem[] }) {
  return (
    <section aria-label={title} className="rounded-lg border border-border bg-surface p-5">
      <h2 className="text-sm font-medium text-muted">{title}</h2>
      <ul className="mt-3 divide-y divide-border text-sm">
        {items.map(({ label, tone, value, to }) => (
          <li key={label} className="flex items-center justify-between gap-3 py-2.5">
            {to ? <Link to={to} className="hover:text-primary hover:underline">{label}</Link> : <span>{label}</span>}
            <StatusBadge tone={tone} label={value} />
          </li>
        ))}
      </ul>
    </section>
  );
}
