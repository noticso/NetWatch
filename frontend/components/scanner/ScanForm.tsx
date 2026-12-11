import { useState, type FormEvent } from 'react';
import { ScanLine } from 'lucide-react';
import Button from '../ui/Button';
import { MAX_SCAN_PORTS, validateScanTimeout } from '../../api/tcp';
import { parsePorts } from '../../utils/ports';
import { validateTarget } from '../../utils/validation';

const field = 'min-h-11 w-full rounded-md border border-border bg-background px-3 font-mono text-sm focus-visible:border-primary focus-visible:outline-none aria-invalid:border-critical';

const presets = [
  { label: 'Common', ports: '21,22,23,25,53,80,110,143,443,445,993,995,3306,3389,5432,8080' },
  { label: 'Web', ports: '80,443,8000,8080,8443' },
  { label: 'Remote access', ports: '22,23,3389,5900' },
];

interface Props { knownTargets: string[]; running: boolean; onScan: (host: string, ports: number[], timeout: number) => void }

export default function ScanForm({ knownTargets, running, onScan }: Props) {
  const [host, setHost] = useState('');
  const [ports, setPorts] = useState(presets[0].ports);
  const [timeout, setTimeoutValue] = useState('2');
  const [touched, setTouched] = useState(false);

  const hostError = validateTarget(host);
  const parsed = parsePorts(ports, MAX_SCAN_PORTS);
  const portsError = 'error' in parsed ? parsed.error : null;
  const timeoutError = validateScanTimeout(Number(timeout));

  function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!hostError && !portsError && !timeoutError && 'ports' in parsed) onScan(host.trim(), parsed.ports, Number(timeout));
  }

  return (
    <form onSubmit={submit} noValidate className="rounded-lg border border-border bg-surface p-5">
      <h2 className="font-medium">Scan TCP ports</h2>
      <p className="mt-1 text-sm text-muted">The backend performs the scan. Only scan hosts you are authorized to test.</p>
      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_2fr_8rem]">
        <label className="block text-sm"><span className="mb-1 block text-muted">Target (IPv4 address or hostname)</span>
          <input value={host} onChange={(e) => setHost(e.target.value)} list="scan-targets" autoComplete="off" spellCheck={false} placeholder="192.168.1.1"
            aria-invalid={touched && hostError ? true : undefined} aria-describedby="host-error" className={field} />
          <datalist id="scan-targets">{knownTargets.map((value) => <option key={value} value={value} />)}</datalist>
          <span id="host-error" className="mt-1 block text-xs text-critical">{touched ? hostError : null}</span>
        </label>
        <div className="text-sm">
          <label htmlFor="scan-ports" className="mb-1 block text-muted">Ports (list or ranges, max {MAX_SCAN_PORTS})</label>
          <input id="scan-ports" value={ports} onChange={(e) => setPorts(e.target.value)} spellCheck={false}
            aria-invalid={touched && portsError ? true : undefined} aria-describedby="ports-help" className={field} />
          <div id="ports-help" className="mt-1 flex flex-wrap items-center gap-2 text-xs">
            {touched && portsError ? <span className="text-critical">{portsError}</span> : <span className="text-muted">{'ports' in parsed ? `${parsed.ports.length} ports` : ''}</span>}
            {presets.map((preset) => (
              <button key={preset.label} type="button" onClick={() => setPorts(preset.ports)} className="rounded border border-border px-2 py-0.5 text-muted hover:border-primary hover:text-foreground">{preset.label}</button>
            ))}
          </div>
        </div>
        <label className="block text-sm"><span className="mb-1 block text-muted">Timeout (s)</span>
          <input type="number" min={0.1} max={5} step={0.1} value={timeout} onChange={(e) => setTimeoutValue(e.target.value)}
            aria-invalid={touched && timeoutError ? true : undefined} className={field} />
          <span className="mt-1 block text-xs text-critical">{touched ? timeoutError : null}</span>
        </label>
      </div>
      <Button type="submit" variant="primary" className="mt-2" icon={<ScanLine size={16} aria-hidden="true" />} loading={running}>{running ? 'Scanning…' : 'Start scan'}</Button>
    </form>
  );
}
