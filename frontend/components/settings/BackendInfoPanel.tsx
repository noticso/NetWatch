import { useCallback } from 'react';
import { getBackendInfo } from '../../api/info';
import useAsync from '../../hooks/useAsync';
import useReconnectSync from '../../hooks/useReconnectSync';
import { ErrorState, LoadingState } from '../ui/StateViews';

/** Versions and runtime come only from GET /info; nothing is hard-coded. */
export default function BackendInfoPanel({ connection }: { connection: number }) {
  const { state, reload, refresh } = useAsync(getBackendInfo, 'backend-info');
  // Re-read after an outage: the backend may have been restarted or upgraded.
  useReconnectSync(connection, useCallback(() => refresh(), [refresh]));

  if (state.status === 'loading') return <LoadingState label="Loading backend information…" />;
  if (state.status === 'error') return <ErrorState title="Unable to load backend information" error={state.error} onRetry={reload} />;
  const info = state.data;
  const items: [string, string][] = [
    ['Name', info.name],
    ['Backend version', info.version],
    ['API version', info.api_version],
    ['Python', info.python_version],
    ['SQLite', info.sqlite_version],
    ['Operating system', `${info.os} ${info.os_release}`.trim()],
    ['Architecture', info.architecture],
  ];
  return (
    <>
      <dl className="grid gap-4 text-sm sm:grid-cols-3">
        {items.map(([label, value]) => (
          <div key={label}><dt className="text-muted">{label}</dt><dd className="mt-1 font-mono break-words">{value}</dd></div>
        ))}
      </dl>
      <p className="mt-4 text-xs text-muted">Operating system and architecture describe where the backend runs, which may be a container or another machine.</p>
    </>
  );
}
