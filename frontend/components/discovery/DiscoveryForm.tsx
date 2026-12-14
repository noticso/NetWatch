import { inputField } from '../ui/fieldStyles';
import { useState, type FormEvent } from 'react';
import { Radar } from 'lucide-react';
import Button from '../ui/Button';
import { validateDiscoveryOptions, type DiscoveryOptions } from '../../api/discovery';
import { parsePorts } from '../../utils/ports';

export type DiscoveryMode = 'standard' | 'advanced';

const field = `${inputField} font-mono`;

interface Props {
  running: boolean;
  onRun: (mode: DiscoveryMode, options: DiscoveryOptions) => void;
  /** Primary subnet detected by the backend, which is what discovery scans. */
  subnet: string | null;
}

export default function DiscoveryForm({ running, onRun, subnet }: Props) {
  const [mode, setMode] = useState<DiscoveryMode>('standard');
  const [timeout, setTimeoutValue] = useState('1');
  const [workers, setWorkers] = useState('20');
  const [probePorts, setProbePorts] = useState('');
  const [error, setError] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const options: DiscoveryOptions = { timeout: Number(timeout), maxWorkers: Number(workers) };
    if (mode === 'advanced' && probePorts.trim()) {
      const parsed = parsePorts(probePorts, 20);
      if ('error' in parsed) { setError(`TCP probe ports: ${parsed.error}`); return; }
      options.tcpPorts = parsed.ports;
    }
    const invalid = validateDiscoveryOptions(options);
    setError(invalid);
    if (!invalid) onRun(mode, options);
  }

  const modeButton = (value: DiscoveryMode, title: string, text: string) => (
    <button type="button" aria-pressed={mode === value} onClick={() => setMode(value)} disabled={running}
      className={`flex-1 rounded-md border p-3 text-left ${mode === value ? 'border-primary bg-primary/10' : 'border-border hover:border-muted'}`}>
      <span className="block text-sm font-medium">{title}</span>
      <span className="mt-1 block text-xs text-muted">{text}</span>
    </button>
  );

  return (
    <form onSubmit={submit} noValidate className="rounded-lg border border-border bg-surface p-5">
      <h2 className="font-medium">Scan the local network</h2>
      <p className="mt-1 text-sm text-muted">
        {subnet
          ? <>Target: <span className="font-mono text-foreground">{subnet}</span>, the primary network detected by the backend.</>
          : 'The backend scans the primary network it detects.'}
        {' '}Only scan networks you are authorized to analyze.
      </p>
      <div role="group" aria-label="Discovery mode" className="mt-4 flex flex-col gap-2 sm:flex-row">
        {modeButton('standard', 'Standard', 'ICMP echo sweep of the local subnet.')}
        {modeButton('advanced', 'Advanced', 'ICMP, then ARP and TCP for hosts that ignore ping. Reports MAC addresses.')}
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-3">
        <label className="block text-sm"><span className="mb-1 block text-muted">Timeout per host (s)</span>
          <input type="number" min={0.1} max={5} step={0.1} value={timeout} onChange={(e) => setTimeoutValue(e.target.value)} className={field} /></label>
        <label className="block text-sm"><span className="mb-1 block text-muted">Concurrent workers</span>
          <input type="number" min={1} max={50} step={1} value={workers} onChange={(e) => setWorkers(e.target.value)} className={field} /></label>
        {mode === 'advanced' && (
          <label className="block text-sm"><span className="mb-1 block text-muted">TCP probe ports (optional)</span>
            <input value={probePorts} onChange={(e) => setProbePorts(e.target.value)} placeholder="Backend defaults" className={field} /></label>
        )}
      </div>
      <p role="alert" className="mt-2 min-h-5 text-xs text-critical">{error}</p>
      <Button type="submit" variant="primary" className="mt-2" icon={<Radar size={16} aria-hidden="true" />} loading={running}>
        {running ? 'Scanning…' : 'Run discovery'}
      </Button>
    </form>
  );
}
