import { useState, type ReactNode } from 'react';
import { Activity, Radar, ScanLine, Server } from 'lucide-react';
import { useSearchParams } from 'react-router';
import { getNetworkScans } from '../api/discovery';
import DiscoveryScanResults from '../components/discovery/DiscoveryScanResults';
import LiveSeriesPanel from '../components/monitoring/LiveSeriesPanel';
import ScanHistory from '../components/scanner/ScanHistory';
import { filterField } from '../components/ui/fieldStyles';
import PageHeader from '../components/ui/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useHostOverviews from '../hooks/useHostOverviews';
import type { HostOverview } from '../api/hostOverview';

const tabs = [
  { id: 'icmp', label: 'ICMP', icon: Activity },
  { id: 'discovery', label: 'Network discovery', icon: Radar },
  { id: 'tcp', label: 'TCP scans', icon: ScanLine },
] as const;
type Tab = (typeof tabs)[number]['id'];
const isTab = (value: string | null): value is Tab => tabs.some((tab) => tab.id === value);

const hostLabel = ({ host }: HostOverview) => `${host.ip_address}${host.hostname ? ` (${host.hostname})` : ''}`;

function HostsGate({ hosts, children }: { hosts: ReturnType<typeof useHostOverviews>; children: (list: HostOverview[]) => ReactNode }) {
  if (hosts.state.status === 'loading') return <LoadingState label="Loading hosts…" />;
  if (hosts.state.status === 'error') return <ErrorState error={hosts.state.error} title="Unable to load hosts" onRetry={hosts.reload} />;
  if (hosts.state.data.length === 0) return <EmptyState icon={<Server size={24} />} title="No registered hosts" description="Add a host or run a discovery to start collecting history." />;
  return <>{children(hosts.state.data)}</>;
}

function ICMPHistory({ hosts }: { hosts: HostOverview[] }) {
  const measured = hosts.find((item) => item.latest !== null) ?? hosts[0];
  const [hostId, setHostId] = useState(measured.host.id);
  const current = hosts.find((item) => item.host.id === hostId) ?? measured;
  const picker = (
    <label><span className="sr-only">Host</span>
      <select value={current.host.id} onChange={(e) => setHostId(Number(e.target.value))} className={`${filterField} font-mono`}>
        {hosts.map((item) => <option key={item.host.id} value={item.host.id}>{hostLabel(item)}{item.latest ? '' : ' · never measured'}</option>)}
      </select>
    </label>
  );
  return <LiveSeriesPanel key={current.host.id} hostId={current.host.id} label={current.host.ip_address} title="Latency and packet loss" actions={picker} />;
}

function DiscoveryHistory() {
  const scans = useAsync((signal) => getNetworkScans(50, signal), 'network-scans:history');
  const [selected, setSelected] = useState<number | null>(null);
  return (
    <section aria-labelledby="discovery-history-title" className="mt-8">
      <h2 id="discovery-history-title" className="mb-2 text-lg font-semibold">Discovery scans</h2>
      <DiscoveryScanResults scans={scans} selected={selected} onSelect={setSelected} />
    </section>
  );
}

export default function HistoryPage() {
  const [params, setParams] = useSearchParams();
  const tab: Tab = isTab(params.get('tab')) ? (params.get('tab') as Tab) : 'icmp';
  const hosts = useHostOverviews();

  return (
    <>
      <PageHeader title="History" description="Measurements and scans stored by the backend." />
      <div role="tablist" aria-label="History type" className="mt-6 flex flex-wrap gap-1 rounded-md border border-border bg-surface p-1">
        {tabs.map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" role="tab" id={`tab-${id}`} aria-selected={tab === id} aria-controls={`panel-${id}`}
            onClick={() => setParams(id === 'icmp' ? {} : { tab: id }, { replace: true })}
            className={`inline-flex min-h-10 flex-1 items-center justify-center gap-2 rounded px-3 text-sm whitespace-nowrap ${tab === id ? 'bg-primary/15 text-primary' : 'text-muted hover:text-foreground'}`}>
            <Icon size={16} aria-hidden="true" />{label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === 'icmp' && <div className="mt-8"><HostsGate hosts={hosts}>{(list) => <ICMPHistory hosts={list} />}</HostsGate></div>}
        {tab === 'discovery' && <DiscoveryHistory />}
        {tab === 'tcp' && <div className="mt-8"><HostsGate hosts={hosts}>{(list) => <ScanHistory hosts={list} revision={0} focusTarget={null} title="TCP scans" />}</HostsGate></div>}
      </div>
    </>
  );
}
