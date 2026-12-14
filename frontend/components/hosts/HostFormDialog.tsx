import { useEffect, useRef, useState, type FormEvent } from 'react';
import { createHost, describeHostConflict, updateHostname } from '../../api/hosts';
import type { Host } from '../../types/host';
import { describeError } from '../../utils/errors';
import { validateHostname, validateIPv4 } from '../../utils/validation';
import Button from '../ui/Button';
import { inputField } from '../ui/fieldStyles';
import InlineMessage from '../ui/InlineMessage';

/** `create` adds a host; `edit` changes or removes the hostname of `host`. */
export type HostFormMode = { kind: 'create' } | { kind: 'edit'; host: Host };

interface Props {
  mode: HostFormMode | null;
  onDone: (host: Host) => void;
  onCancel: () => void;
}

export default function HostFormDialog({ mode, onDone, onCancel }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [ip, setIp] = useState('');
  const [hostname, setHostname] = useState('');
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (mode && !dialog.open) {
      setIp(mode.kind === 'edit' ? mode.host.ip_address : '');
      setHostname(mode.kind === 'edit' ? mode.host.hostname ?? '' : '');
      setTouched(false);
      setError(null);
      dialog.showModal();
    }
    if (!mode && dialog.open) dialog.close();
  }, [mode]);

  const creating = mode?.kind === 'create';
  const ipError = creating ? validateIPv4(ip) : null;
  const hostnameError = validateHostname(hostname);
  const unchanged = mode?.kind === 'edit' && (hostname.trim() || null) === mode.host.hostname;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!mode || ipError || hostnameError || unchanged) return;
    setBusy(true);
    setError(null);
    try {
      const host = mode.kind === 'create' ? await createHost(ip, hostname) : await updateHostname(mode.host.ip_address, hostname);
      onDone(host);
    } catch (failure) {
      setError(describeHostConflict(failure) ?? describeError(failure, mode.kind === 'create' ? 'Unable to add the host' : 'Unable to update the hostname'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog ref={ref} onCancel={(event) => { event.preventDefault(); if (!busy) onCancel(); }} aria-labelledby="host-form-title"
      className="m-auto w-[min(30rem,calc(100%-2rem))] rounded-lg border border-border bg-surface p-6 text-foreground backdrop:bg-black/60">
      <form onSubmit={submit} noValidate>
        <h2 id="host-form-title" className="text-lg font-semibold">{creating ? 'Add host' : 'Edit hostname'}</h2>
        <p className="mt-2 text-sm text-muted">
          {creating ? 'Registers a host without checking it. Start monitoring it from Monitoring.' : 'Leave the hostname empty to remove it.'}
        </p>
        <div className="mt-4 space-y-4">
          <label className="block text-sm">
            <span className="mb-1 block font-medium">IPv4 address</span>
            <input value={ip} onChange={(event) => setIp(event.target.value)} disabled={!creating || busy} readOnly={!creating}
              inputMode="decimal" autoComplete="off" spellCheck={false} placeholder="192.168.1.10"
              aria-invalid={touched && ipError ? true : undefined} aria-describedby="host-ip-help" className={`${inputField} font-mono`} />
            {creating && <span id="host-ip-help" className={`mt-1 block text-xs ${touched && ipError ? 'text-critical' : 'text-muted'}`}>{(touched && ipError) || 'The address cannot be changed later.'}</span>}
          </label>
          <label className="block text-sm">
            <span className="mb-1 block font-medium">Hostname <span className="font-normal text-muted">(optional)</span></span>
            <input value={hostname} onChange={(event) => setHostname(event.target.value)} disabled={busy}
              autoComplete="off" spellCheck={false} placeholder="nas.local"
              aria-invalid={hostnameError ? true : undefined} aria-describedby="host-name-help" className={`${inputField} font-mono`} />
            <span id="host-name-help" className={`mt-1 block text-xs ${hostnameError ? 'text-critical' : 'text-muted'}`}>{hostnameError ?? 'A label for this host; it is not resolved.'}</span>
          </label>
        </div>
        {error && <div className="mt-4"><InlineMessage message={{ tone: 'error', text: error }} /></div>}
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="ghost" onClick={onCancel} disabled={busy}>Cancel</Button>
          <Button type="submit" variant="primary" loading={busy} disabled={Boolean(hostnameError) || unchanged || (touched && Boolean(ipError))}>
            {creating ? 'Add host' : 'Save hostname'}
          </Button>
        </div>
      </form>
    </dialog>
  );
}
