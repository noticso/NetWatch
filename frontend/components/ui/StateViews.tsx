import type { ReactNode } from 'react';
import { AlertCircle, Inbox, LoaderCircle } from 'lucide-react';
import Button from './Button';
import { describeError } from '../../utils/errors';

const box = 'rounded-lg border border-border bg-surface p-6';

export function LoadingState({ label }: { label: string }) {
  return (
    <p role="status" className={`flex items-center gap-3 text-muted ${box}`}>
      <LoaderCircle size={20} aria-hidden="true" className="animate-spin motion-reduce:animate-none" />{label}
    </p>
  );
}

export function EmptyState({ title, description, icon, action }: { title: string; description?: string; icon?: ReactNode; action?: ReactNode }) {
  return (
    <div role="status" className={box}>
      <span className="mb-3 block text-muted" aria-hidden="true">{icon ?? <Inbox size={24} />}</span>
      <h2 className="font-medium">{title}</h2>
      {description && <p className="mt-2 text-sm text-muted">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/** `error` (when given) produces a specific cause: backend unreachable, timeout, HTTP status or backend detail. */
export function ErrorState({ title, description, error, onRetry }: { title: string; description?: string; error?: unknown; onRetry?: () => void }) {
  return (
    <div role="alert" className={box}>
      <h2 className="flex items-center gap-2 font-medium"><AlertCircle size={20} className="text-warning" aria-hidden="true" />{title}</h2>
      <p className="mt-2 text-sm text-muted">{description ?? (error === undefined ? 'The request could not be completed. Please try again.' : describeError(error, 'Request failed'))}</p>
      {onRetry && <Button variant="secondary" className="mt-4 border-primary text-primary" onClick={onRetry}>Retry</Button>}
    </div>
  );
}
