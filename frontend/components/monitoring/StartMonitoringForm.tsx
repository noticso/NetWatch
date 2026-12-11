import { useState, type FormEvent } from 'react';
import { Play, Zap } from 'lucide-react';
import Button from '../ui/Button';
import { validateInterval, validateTarget } from '../../utils/validation';

const field = 'min-h-11 w-full rounded-md border border-border bg-background px-3 text-sm focus-visible:border-primary focus-visible:outline-none aria-invalid:border-critical';
const presets = [30, 60, 300, 900, 3600];

interface Props {
  knownTargets: string[];
  busy: 'start' | 'check' | null;
  onStart: (target: string, interval: number) => void;
  onCheck: (target: string) => void;
}

export default function StartMonitoringForm({ knownTargets, busy, onStart, onCheck }: Props) {
  const [target, setTarget] = useState('');
  const [interval, setIntervalValue] = useState('60');
  const [touched, setTouched] = useState(false);
  const targetError = validateTarget(target);
  const intervalError = validateInterval(Number(interval));

  function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!targetError && !intervalError) onStart(target.trim(), Number(interval));
  }

  function check() {
    setTouched(true);
    if (!targetError) onCheck(target.trim());
  }

  return (
    <form onSubmit={submit} noValidate className="rounded-lg border border-border bg-surface p-5">
      <h2 className="font-medium">Monitor a target</h2>
      <p className="mt-1 text-sm text-muted">Periodic checks run in the backend scheduler and continue when this page is closed.</p>
      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_12rem_auto] lg:items-start">
        <label className="block text-sm">
          <span className="mb-1 block text-muted">Target (IPv4 address or hostname)</span>
          <input value={target} onChange={(event) => setTarget(event.target.value)} list="known-targets" autoComplete="off" spellCheck={false}
            aria-invalid={touched && targetError ? true : undefined} aria-describedby="target-error" placeholder="192.168.1.1" className={`${field} font-mono`} />
          <datalist id="known-targets">{knownTargets.map((value) => <option key={value} value={value} />)}</datalist>
          <span id="target-error" className="mt-1 block text-xs text-critical">{touched ? targetError : null}</span>
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-muted">Interval (seconds)</span>
          <input type="number" inputMode="numeric" min={10} max={86400} step={1} value={interval} list="interval-presets"
            onChange={(event) => setIntervalValue(event.target.value)} aria-invalid={touched && intervalError ? true : undefined}
            aria-describedby="interval-error" className={`${field} font-mono`} />
          <datalist id="interval-presets">{presets.map((value) => <option key={value} value={value} />)}</datalist>
          <span id="interval-error" className="mt-1 block text-xs text-critical">{touched ? intervalError : null}</span>
        </label>
        <div className="flex flex-wrap gap-2 lg:mt-6">
          <Button type="submit" variant="primary" icon={<Play size={16} aria-hidden="true" />} loading={busy === 'start'} disabled={busy !== null}>Start monitoring</Button>
          <Button icon={<Zap size={16} aria-hidden="true" />} onClick={check} loading={busy === 'check'} disabled={busy !== null}>Check now</Button>
        </div>
      </div>
    </form>
  );
}
