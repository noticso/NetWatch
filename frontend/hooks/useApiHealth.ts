import { useEffect, useState } from 'react';
import { checkApiHealth } from '../api/health';

export type ApiHealthStatus = 'checking' | 'reachable' | 'unavailable';

/** `recheck` changes (e.g. on WebSocket reconnection) trigger an immediate check instead of waiting up to 30 s. */
export default function useApiHealth(recheck = 0): ApiHealthStatus {
  const [status, setStatus] = useState<ApiHealthStatus>('checking');

  useEffect(() => {
    let active = true;
    let controller: AbortController;
    let nextCheck: ReturnType<typeof setTimeout> | undefined;
    let timeout: ReturnType<typeof setTimeout> | undefined;

    async function check() {
      controller = new AbortController();
      timeout = setTimeout(() => controller.abort(), 5000);
      try {
        await checkApiHealth(controller.signal);
        if (active) setStatus('reachable');
      } catch {
        if (active) setStatus('unavailable');
      } finally {
        clearTimeout(timeout);
        // Schedule after completion to avoid overlapping requests.
        if (active) nextCheck = setTimeout(check, 30000);
      }
    }

    void check();
    return () => {
      active = false;
      clearTimeout(nextCheck);
      clearTimeout(timeout);
      controller.abort();
    };
  }, [recheck]);

  return status;
}
