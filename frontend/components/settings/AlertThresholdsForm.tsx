import { useEffect, useState, type FormEvent } from 'react';
import { RotateCcw, Save, Undo2 } from 'lucide-react';
import { DEFAULT_ALERT_CONFIG, updateAlertConfig, validateAlertConfig } from '../../api/alerts';
import type { AlertConfig } from '../../types/alert';
import { describeError } from '../../utils/errors';
import Button from '../ui/Button';
import InlineMessage, { type Message } from '../ui/InlineMessage';

type Draft = Record<keyof AlertConfig, string>;

const fields: { key: keyof AlertConfig; label: string; unit: string; help: string; step: string; min: string; max?: string }[] = [
  { key: 'latency_threshold', label: 'Latency threshold', unit: 'ms', help: 'A check is anomalous when the average round-trip time exceeds this value.', step: '0.1', min: '0.1' },
  { key: 'packet_loss_threshold', label: 'Packet loss threshold', unit: '%', help: 'A check is anomalous when packet loss reaches this percentage.', step: '0.1', min: '0.1', max: '100' },
  { key: 'failure_threshold', label: 'Checks to open an alert', unit: 'checks', help: 'Consecutive anomalous checks before an alert is triggered.', step: '1', min: '1' },
  { key: 'recovery_threshold', label: 'Checks to resolve an alert', unit: 'checks', help: 'Consecutive normal checks before an alert is resolved.', step: '1', min: '1' },
];

const toDraft = (config: AlertConfig): Draft => ({
  latency_threshold: String(config.latency_threshold), packet_loss_threshold: String(config.packet_loss_threshold),
  failure_threshold: String(config.failure_threshold), recovery_threshold: String(config.recovery_threshold),
});
const fromDraft = (draft: Draft): AlertConfig => ({
  latency_threshold: Number(draft.latency_threshold), packet_loss_threshold: Number(draft.packet_loss_threshold),
  failure_threshold: Number(draft.failure_threshold), recovery_threshold: Number(draft.recovery_threshold),
});
const sameConfig = (a: AlertConfig, b: AlertConfig) => fields.every(({ key }) => a[key] === b[key]);

interface Props { saved: AlertConfig; onSaved: (config: AlertConfig) => void; onDirtyChange: (dirty: boolean) => void }

export default function AlertThresholdsForm({ saved, onSaved, onDirtyChange }: Props) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(saved));
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);
  const current = fromDraft(draft);
  const errors = validateAlertConfig(current);
  const hasErrors = Object.keys(errors).length > 0;
  const dirty = fields.some(({ key }) => draft[key].trim() !== String(saved[key]));
  const isDefault = sameConfig(current, DEFAULT_ALERT_CONFIG);

  useEffect(() => { onDirtyChange(dirty); }, [dirty, onDirtyChange]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (hasErrors || !dirty) return;
    setSaving(true);
    setMessage(null);
    try {
      const stored = await updateAlertConfig(current);
      onSaved(stored);
      setDraft(toDraft(stored));
      setMessage({ tone: 'success', text: 'Alert thresholds saved. They apply to the next monitoring checks.' });
    } catch (error) {
      setMessage({ tone: 'error', text: describeError(error, 'Unable to save the alert thresholds') });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate>
      <div className="grid gap-5 md:grid-cols-2">
        {fields.map(({ key, label, unit, help, step, min, max }) => (
          <label key={key} className="block text-sm">
            <span className="mb-1 block font-medium">{label}</span>
            <span className="relative block">
              <input type="number" inputMode="decimal" step={step} min={min} max={max} value={draft[key]} disabled={saving}
                onChange={(event) => { setDraft({ ...draft, [key]: event.target.value }); setMessage(null); }}
                aria-invalid={errors[key] ? true : undefined} aria-describedby={`${key}-help`}
                className="min-h-11 w-full rounded-md border border-border bg-background py-2 pr-16 pl-3 font-mono text-sm focus-visible:border-primary focus-visible:outline-none aria-invalid:border-critical" />
              <span className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-xs text-muted">{unit}</span>
            </span>
            <span id={`${key}-help`} className={`mt-1 block text-xs ${errors[key] ? 'text-critical' : 'text-muted'}`}>{errors[key] ?? help}</span>
          </label>
        ))}
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <Button type="submit" variant="primary" icon={<Save size={16} aria-hidden="true" />} loading={saving} disabled={!dirty || hasErrors}>Save changes</Button>
        <Button icon={<Undo2 size={16} aria-hidden="true" />} disabled={!dirty || saving} onClick={() => { setDraft(toDraft(saved)); setMessage(null); }}>Discard</Button>
        <Button variant="ghost" icon={<RotateCcw size={16} aria-hidden="true" />} disabled={isDefault || saving}
          onClick={() => { setDraft(toDraft(DEFAULT_ALERT_CONFIG)); setMessage({ tone: 'success', text: 'Default values loaded. Save to apply them.' }); }}>Load defaults</Button>
        {dirty && !saving && <span role="status" className="text-xs text-warning">Unsaved changes</span>}
      </div>
      <div className="mt-3"><InlineMessage message={message} /></div>
    </form>
  );
}
