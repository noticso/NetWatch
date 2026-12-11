import { useEffect, useState } from 'react';
import { AlertCircle, LoaderCircle, Network, RefreshCw } from 'lucide-react';
import { getHosts } from '../api/hosts';
import HostsTable from '../components/HostsTable';
import type { Host } from '../types/host';

type HostsState =
  | { status: 'loading' }
  | { status: 'success'; hosts: Host[] }
  | { status: 'error' };

export default function HostsPage() {
  const [state, setState] = useState<HostsState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 15000);
    let active = true;

    getHosts(controller.signal)
      .then((hosts) => { if (active) setState({ status: 'success', hosts }); })
      .catch(() => { if (active) setState({ status: 'error' }); })
      .finally(() => window.clearTimeout(timeout));

    return () => {
      active = false;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [attempt]);

  function reload() {
    setState({ status: 'loading' });
    setAttempt((previous) => previous + 1);
  }

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Hosts</h1>
          <p className="mt-2 text-sm text-muted">Registered devices. Registration does not indicate current reachability.</p>
        </div>
        <button type="button" onClick={reload} disabled={state.status === 'loading'}
          className="inline-flex min-h-11 items-center gap-2 rounded-md border border-border bg-surface px-4 text-sm hover:border-primary disabled:cursor-wait disabled:opacity-50">
          <RefreshCw size={16} aria-hidden="true" />Refresh
        </button>
      </div>
      <div className="mt-8" aria-busy={state.status === 'loading'}>
        {state.status === 'loading' && (
          <p role="status" className="flex items-center gap-3 rounded-lg border border-border bg-surface p-6 text-muted">
            <LoaderCircle size={20} aria-hidden="true" className="animate-spin motion-reduce:animate-none" />Loading hosts…
          </p>
        )}
        {state.status === 'error' && (
          <div role="alert" className="rounded-lg border border-border bg-surface p-6">
            <h2 className="flex items-center gap-2 font-medium"><AlertCircle size={20} className="text-warning" aria-hidden="true" />Unable to load hosts</h2>
            <p className="mt-2 text-sm text-muted">The request could not be completed. Please try again.</p>
            <button type="button" onClick={reload} className="mt-4 min-h-11 rounded-md border border-primary px-4 text-sm font-medium text-primary hover:bg-primary/10">Retry</button>
          </div>
        )}
        {state.status === 'success' && (state.hosts.length === 0 ? (
          <div role="status" className="rounded-lg border border-border bg-surface p-6">
            <Network size={24} className="mb-3 text-muted" aria-hidden="true" />
            <h2 className="font-medium">No hosts registered</h2>
            <p className="mt-2 text-sm text-muted">There are no saved hosts to display.</p>
          </div>
        ) : (
          <>
            <p role="status" className="mb-3 text-sm text-muted">{state.hosts.length} registered {state.hosts.length === 1 ? 'host' : 'hosts'}</p>
            <HostsTable hosts={state.hosts} />
          </>
        ))}
      </div>
    </>
  );
}
