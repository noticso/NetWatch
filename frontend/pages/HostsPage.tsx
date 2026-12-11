import { useMemo, useState } from 'react';
import { Network, RefreshCw, Search } from 'lucide-react';
import HostsTable from '../components/HostsTable';
import Button from '../components/ui/Button';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useHostOverviews from '../hooks/useHostOverviews';
import { filterAndSortHosts, type HostQuery, type HostSortKey } from '../utils/hostFilters';

const reachabilityOptions: { value: HostQuery['reachability']; label: string }[] = [
  { value: 'all', label: 'Any reachability' },
  { value: 'ONLINE', label: 'Online' },
  { value: 'OFFLINE', label: 'Offline' },
  { value: 'UNKNOWN', label: 'Unknown' },
];

const severityOptions: { value: HostQuery['severity']; label: string }[] = [
  { value: 'all', label: 'Any alert state' },
  { value: 'CRITICAL', label: 'Critical alerts' },
  { value: 'WARNING', label: 'Warning alerts' },
  { value: 'none', label: 'No active alerts' },
];

const field = 'min-h-11 rounded-md border border-border bg-surface px-3 text-sm focus-visible:border-primary focus-visible:outline-none';

export default function HostsPage() {
  const { state, reload } = useHostOverviews();
  const [query, setQuery] = useState<HostQuery>({ search: '', reachability: 'all', severity: 'all', sort: 'ip', direction: 'asc' });

  const visible = useMemo(() => (state.status === 'success' ? filterAndSortHosts(state.data, query) : []), [state, query]);

  function sortBy(key: HostSortKey) {
    setQuery((previous) => ({ ...previous, sort: key, direction: previous.sort === key && previous.direction === 'asc' ? 'desc' : 'asc' }));
  }

  return (
    <>
      <PageHeader title="Hosts"
        description="Devices registered by monitoring or discovery. Reachability comes from the latest stored measurement; alerts from the backend alert engine."
        actions={<Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={reload} loading={state.status === 'loading'}>Refresh</Button>} />
      <div className="mt-8" aria-busy={state.status === 'loading'}>
        {state.status === 'loading' && <LoadingState label="Loading hosts…" />}
        {state.status === 'error' && <ErrorState title="Unable to load hosts" onRetry={reload} />}
        {state.status === 'success' && (state.data.length === 0 ? (
          <EmptyState icon={<Network size={24} />} title="No hosts registered"
            description="Hosts appear here after they are monitored or found by a network discovery." />
        ) : (
          <>
            <div className="mb-4 flex flex-wrap items-center gap-3">
              <label className="relative min-w-60 flex-1 sm:max-w-sm">
                <span className="sr-only">Search by IP address or hostname</span>
                <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted" />
                <input type="search" value={query.search} placeholder="Search IP or hostname"
                  onChange={(event) => setQuery({ ...query, search: event.target.value })} className={`${field} w-full pl-9`} />
              </label>
              <label>
                <span className="sr-only">Filter by reachability</span>
                <select value={query.reachability} onChange={(event) => setQuery({ ...query, reachability: event.target.value as HostQuery['reachability'] })} className={field}>
                  {reachabilityOptions.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
              <label>
                <span className="sr-only">Filter by alert severity</span>
                <select value={query.severity} onChange={(event) => setQuery({ ...query, severity: event.target.value as HostQuery['severity'] })} className={field}>
                  {severityOptions.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
              <p role="status" className="text-sm text-muted">
                {visible.length} of {state.data.length} {state.data.length === 1 ? 'host' : 'hosts'}
              </p>
            </div>
            {visible.length === 0
              ? <EmptyState icon={<Search size={24} />} title="No matching hosts" description="Change the search or the filters." />
              : <HostsTable items={visible} sort={query} onSort={sortBy} />}
          </>
        ))}
      </div>
    </>
  );
}
