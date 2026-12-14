import { filterField } from '../components/ui/fieldStyles';
import { useMemo, useState } from 'react';
import { Network, Plus, RefreshCw, Search } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router';
import InlineMessage from '../components/ui/InlineMessage';
import HostFormDialog from '../components/hosts/HostFormDialog';
import HostsTable from '../components/HostsTable';
import Button from '../components/ui/Button';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useHostOverviews from '../hooks/useHostOverviews';
import useMonitoringJobs from '../hooks/useMonitoringJobs';
import { jobsByHost } from '../utils/jobs';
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

const field = filterField;

export default function HostsPage() {
  const { state, reload, refresh } = useHostOverviews();
  const [adding, setAdding] = useState(false);
  const navigate = useNavigate();
  // Confirmation passed by the host detail page after a deletion.
  const notice = (useLocation().state as { notice?: string } | null)?.notice ?? null;
  const jobs = useMonitoringJobs();
  const jobMap = useMemo(() => (jobs.state.status === 'success' ? jobsByHost(jobs.state.data) : null), [jobs.state]);
  const [query, setQuery] = useState<HostQuery>({ search: '', reachability: 'all', severity: 'all', sort: 'ip', direction: 'asc' });

  const visible = useMemo(() => (state.status === 'success' ? filterAndSortHosts(state.data, query) : []), [state, query]);

  function sortBy(key: HostSortKey) {
    setQuery((previous) => ({ ...previous, sort: key, direction: previous.sort === key && previous.direction === 'asc' ? 'desc' : 'asc' }));
  }

  return (
    <>
      <PageHeader title="Hosts"
        description="Devices registered manually, by monitoring or by discovery. Reachability comes from the latest stored measurement; alerts from the backend alert engine."
        actions={<>
          <Button variant="primary" icon={<Plus size={16} aria-hidden="true" />} onClick={() => setAdding(true)}>Add host</Button>
          <Button icon={<RefreshCw size={16} aria-hidden="true" />} onClick={() => { reload(); jobs.reload(); }} loading={state.status === 'loading'}>Refresh</Button>
        </>} />
      <HostFormDialog mode={adding ? { kind: 'create' } : null} onCancel={() => setAdding(false)}
        onDone={(host) => { setAdding(false); refresh(); navigate(`/hosts/${host.ip_address}`); }} />
      {notice && <div className="mt-6"><InlineMessage message={{ tone: 'success', text: notice }} /></div>}
      <div className="mt-8" aria-busy={state.status === 'loading'}>
        {state.status === 'loading' && <LoadingState label="Loading hosts…" />}
        {state.status === 'error' && <ErrorState error={state.error} title="Unable to load hosts" onRetry={reload} />}
        {state.status === 'success' && (state.data.length === 0 ? (
          <EmptyState icon={<Network size={24} />} title="No hosts registered"
            description="Add a host manually, or hosts appear here after they are monitored or found by a network discovery." />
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
              : <HostsTable items={visible} sort={query} onSort={sortBy} jobs={jobMap} />}
            {jobs.state.status === 'error' && <p className="mt-2 text-sm text-warning">Monitoring status is unavailable: scheduler jobs could not be loaded.</p>}
          </>
        ))}
      </div>
    </>
  );
}
