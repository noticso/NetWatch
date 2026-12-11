import { useEffect, useState } from 'react';
import { Network, RefreshCw } from 'lucide-react';
import Button from '../components/ui/Button';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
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
      <PageHeader title="Hosts" description="Registered devices. Registration does not indicate current reachability."
        actions={<Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={reload} loading={state.status === 'loading'}>Refresh</Button>} />
      <div className="mt-8" aria-busy={state.status === 'loading'}>
        {state.status === 'loading' && <LoadingState label="Loading hosts…" />}
        {state.status === 'error' && <ErrorState title="Unable to load hosts" onRetry={reload} />}
        {state.status === 'success' && (state.hosts.length === 0 ? (
          <EmptyState icon={<Network size={24} />} title="No hosts registered" description="There are no saved hosts to display." />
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
