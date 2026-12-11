import type { HostCounts } from '../../utils/overview';

const segments = [
  { key: 'online', label: 'Online', color: 'bg-success' },
  { key: 'offline', label: 'Offline', color: 'bg-critical' },
  { key: 'unknown', label: 'Unknown', color: 'bg-unknown' },
] as const;

/** Stacked bar of host reachability; labels carry the numbers so colour is never the only cue. */
export default function HostDistribution({ counts }: { counts: HostCounts }) {
  return (
    <div>
      <div className="flex h-2.5 overflow-hidden rounded-full bg-border" role="img"
        aria-label={`${counts.online} online, ${counts.offline} offline, ${counts.unknown} unknown of ${counts.total} hosts`}>
        {segments.map(({ key, color }) => counts[key] > 0 && (
          <div key={key} className={color} style={{ width: `${(counts[key] / counts.total) * 100}%` }} />
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {segments.map(({ key, label, color }) => (
          <li key={key} className="inline-flex items-center gap-2">
            <span aria-hidden="true" className={`size-2 rounded-full ${color}`} />{label}
            <span className="font-mono tabular-nums">{counts[key]}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
