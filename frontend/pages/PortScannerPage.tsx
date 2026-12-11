import { useMemo, useState } from 'react';
import { runTCPScan } from '../api/tcp';
import PortResultsTable from '../components/scanner/PortResultsTable';
import ScanForm from '../components/scanner/ScanForm';
import ScanHistory from '../components/scanner/ScanHistory';
import IndeterminateProgress from '../components/ui/IndeterminateProgress';
import InlineMessage, { type Message } from '../components/ui/InlineMessage';
import PageHeader from '../components/ui/PageHeader';
import { ErrorState, LoadingState } from '../components/ui/StateViews';
import useHostOverviews from '../hooks/useHostOverviews';
import type { TCPScanResponse } from '../types/tcp';
import { describeError } from '../utils/errors';

export default function PortScannerPage() {
  const hosts = useHostOverviews();
  const [running, setRunning] = useState<{ host: string; count: number; startedAt: number } | null>(null);
  const [result, setResult] = useState<{ response: TCPScanResponse; finishedAt: string } | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [revision, setRevision] = useState(0);

  const hostList = hosts.state.status === 'success' ? hosts.state.data : [];
  const knownTargets = useMemo(() => hostList.map(({ host }) => host.ip_address), [hostList]);

  async function scan(host: string, ports: number[], timeout: number) {
    setRunning({ host, count: ports.length, startedAt: Date.now() });
    setMessage(null);
    try {
      const response = await runTCPScan(host, ports, timeout);
      setResult({ response, finishedAt: new Date().toISOString() });
      setRevision((value) => value + 1);
      hosts.refresh(); // a first scan registers the host
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, `Scan of ${host} failed`) });
    } finally {
      setRunning(null);
    }
  }

  return (
    <>
      <PageHeader title="Port Scanner" description="Check which TCP ports accept connections on an authorized host." />
      <div className="mt-6 space-y-3">
        <ScanForm knownTargets={knownTargets} running={running !== null} onScan={scan} />
        {running && <IndeterminateProgress startedAt={running.startedAt} label={`Scanning ${running.count} ports on ${running.host}…`} />}
        <InlineMessage message={message} />
      </div>

      {result && (
        <section aria-labelledby="result-title" className="mt-8">
          <h2 id="result-title" className="mb-1 text-lg font-semibold">Result · <span className="font-mono">{result.response.host}</span></h2>
          <p className="mb-4 text-sm text-muted">{result.response.ports.length} ports checked</p>
          <PortResultsTable rows={result.response.ports} serviceAvailable />
        </section>
      )}

      {hosts.state.status === 'loading' && <div className="mt-10"><LoadingState label="Loading hosts…" /></div>}
      {hosts.state.status === 'error' && <div className="mt-10"><ErrorState error={hosts.state.error} title="Unable to load scan history" onRetry={hosts.reload} /></div>}
      {hosts.state.status === 'success' && <ScanHistory hosts={hostList} revision={revision} focusTarget={result?.response.host ?? null} />}
    </>
  );
}
