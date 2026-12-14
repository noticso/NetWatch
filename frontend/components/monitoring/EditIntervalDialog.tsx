import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { MonitoringJob } from '../../types/scheduler';
import { jobLabel } from '../../utils/jobs';
import { validateInterval } from '../../utils/validation';
import Button from '../ui/Button';
import { inputField } from '../ui/fieldStyles';

interface Props {
  job: MonitoringJob | null;
  busy: boolean;
  onSave: (interval: number) => void;
  onCancel: () => void;
}

export default function EditIntervalDialog({ job, busy, onSave, onCancel }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [value, setValue] = useState('');
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (job && !dialog.open) { setValue(String(job.interval)); dialog.showModal(); }
    if (!job && dialog.open) dialog.close();
  }, [job]);

  const error = validateInterval(Number(value));
  const unchanged = job !== null && Number(value) === job.interval;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!error && !unchanged) onSave(Number(value));
  }

  return (
    <dialog ref={ref} onCancel={(event) => { event.preventDefault(); if (!busy) onCancel(); }} aria-labelledby="interval-title"
      className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-lg border border-border bg-surface p-6 text-foreground backdrop:bg-black/60">
      <form onSubmit={submit} noValidate>
        <h2 id="interval-title" className="text-lg font-semibold">Edit monitoring interval</h2>
        <p className="mt-2 text-sm text-muted">
          {job ? `${jobLabel(job)} (${job.ip_address})` : ''}{job?.paused ? ' — the job stays paused.' : ''}
        </p>
        <label className="mt-4 block text-sm">
          <span className="mb-1 block font-medium">Interval (seconds)</span>
          <input type="number" inputMode="numeric" min={10} max={86400} step={1} value={value} disabled={busy}
            onChange={(event) => setValue(event.target.value)} aria-invalid={error ? true : undefined} aria-describedby="interval-edit-help"
            className={`${inputField} font-mono`} />
          <span id="interval-edit-help" className={`mt-1 block text-xs ${error ? 'text-critical' : 'text-muted'}`}>{error ?? 'Between 10 and 86400 seconds.'}</span>
        </label>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="ghost" onClick={onCancel} disabled={busy}>Cancel</Button>
          <Button type="submit" variant="primary" loading={busy} disabled={Boolean(error) || unchanged}>Save interval</Button>
        </div>
      </form>
    </dialog>
  );
}
