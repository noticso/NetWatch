import { useCallback, useEffect, useState } from 'react';
import { getAlertConfig } from '../api/alerts';
import BackendInfoPanel from '../components/settings/BackendInfoPanel';
import AlertThresholdsForm from '../components/settings/AlertThresholdsForm';
import SettingsSection from '../components/settings/SettingsSection';
import PageHeader from '../components/ui/PageHeader';
import StatusBadge from '../components/ui/StatusBadge';
import { ErrorState, LoadingState } from '../components/ui/StateViews';
import useAsync from '../hooks/useAsync';
import useDashboardNotifications from '../hooks/useDashboardNotifications';
import { version } from '../package.json';
import { API_BASE } from '../api/client';

const liveLabels = { connected: 'Connected', connecting: 'Connecting', reconnecting: 'Reconnecting' } as const;

export default function SettingsPage() {
  const config = useAsync(getAlertConfig, 'alert-config');
  const { live } = useDashboardNotifications();
  const [dirty, setDirty] = useState(false);
  const onDirtyChange = useCallback((value: boolean) => setDirty(value), []);

  // Warn before closing or reloading the tab with unsaved changes.
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  return (
    <>
      <PageHeader title="Settings" description="Configuration stored by the backend. Only settings the backend supports are shown." />
      <div className="mt-8 space-y-6">
        <SettingsSection id="alerts" title="Alert thresholds" description="Rules the backend alert engine applies to every ICMP check. Stored in the database and kept across restarts.">
          {config.state.status === 'loading' && <LoadingState label="Loading alert configuration…" />}
          {config.state.status === 'error' && <ErrorState title="Unable to load the alert configuration" error={config.state.error} onRetry={config.reload} />}
          {config.state.status === 'success' && (
            <AlertThresholdsForm saved={config.state.data} onDirtyChange={onDirtyChange}
              onSaved={(stored) => config.mutate(() => stored)} />
          )}
        </SettingsSection>

        <SettingsSection id="backend" title="Backend" description="Version and runtime reported by the backend.">
          <BackendInfoPanel connection={live.connection} />
        </SettingsSection>

        <SettingsSection id="application" title="Application" description="Interface information. Backend connectivity is shown live in the header.">
          <dl className="grid gap-4 text-sm sm:grid-cols-3">
            <div><dt className="text-muted">Frontend version</dt><dd className="mt-1 font-mono">{version}</dd></div>
            <div><dt className="text-muted">Live updates</dt><dd className="mt-1"><StatusBadge tone={live.status === 'connected' ? 'success' : 'warning'} label={liveLabels[live.status]} /></dd></div>
            <div><dt className="text-muted">Backend API</dt><dd className="mt-1 font-mono">{API_BASE}</dd></div>
          </dl>
        </SettingsSection>
      </div>
    </>
  );
}
