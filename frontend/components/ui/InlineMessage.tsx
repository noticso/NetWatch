import { CheckCircle2, AlertCircle } from 'lucide-react';

export interface Message { tone: 'success' | 'error'; text: string }

export default function InlineMessage({ message }: { message: Message | null }) {
  return (
    <div role={message?.tone === 'error' ? 'alert' : 'status'} aria-live="polite">
      {message && (
        <p className={`flex items-start gap-2 rounded-md border px-3 py-2 text-sm ${message.tone === 'error' ? 'border-critical/40 bg-critical/10 text-critical' : 'border-success/40 bg-success/10 text-success'}`}>
          {message.tone === 'error' ? <AlertCircle size={16} className="mt-0.5 shrink-0" aria-hidden="true" /> : <CheckCircle2 size={16} className="mt-0.5 shrink-0" aria-hidden="true" />}
          {message.text}
        </p>
      )}
    </div>
  );
}
