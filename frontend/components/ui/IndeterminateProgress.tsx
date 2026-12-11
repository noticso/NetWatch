import { useEffect, useState } from 'react';

/** Activity indicator for operations without real progress data, with true elapsed time. */
export default function IndeterminateProgress({ label, startedAt }: { label: string; startedAt: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor((now - startedAt) / 1000));
  return (
    <div role="status" className="rounded-lg border border-running/30 bg-running/5 p-4">
      <div className="flex items-center justify-between gap-3 text-sm">
        <span className="text-running">{label}</span>
        <span className="font-mono text-xs text-muted tabular-nums">{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')} elapsed</span>
      </div>
      <div className="mt-3 h-1 overflow-hidden rounded-full bg-border" aria-hidden="true">
        <div className="h-full w-1/3 animate-[indeterminate_1.4s_ease-in-out_infinite] rounded-full bg-running motion-reduce:w-full motion-reduce:animate-pulse" />
      </div>
    </div>
  );
}
