import { useState, type ReactNode } from 'react';
import { LatencyChart, PacketLossChart } from '../charts/MeasurementCharts';
import { EmptyState, ErrorState, LoadingState } from '../ui/StateViews';
import useMeasurementSeries, { SERIES_CAP } from '../../hooks/useMeasurementSeries';

const windows = [20, 50, SERIES_CAP];

export default function LiveSeriesPanel({ hostId, label, actions, title = 'Live trend', headingLevel = 'h2' }: {
  hostId: number; label: string; actions?: ReactNode; title?: string; headingLevel?: 'h2' | 'h3';
}) {
  const Heading = headingLevel;
  const { state, reload } = useMeasurementSeries(hostId);
  const [size, setSize] = useState(50);

  return (
    <section aria-labelledby={`series-title-${hostId}`} className="mt-8">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Heading id={`series-title-${hostId}`} className="text-lg font-semibold">{title} · <span className="font-mono">{label}</span></Heading>
        <div className="flex flex-wrap items-center gap-3">
        {actions}
        <div role="group" aria-label="Measurements shown" className="flex rounded-md border border-border p-0.5">
          {windows.map((value) => (
            <button key={value} type="button" aria-pressed={size === value} onClick={() => setSize(value)}
              className={`min-h-9 rounded px-3 text-xs ${size === value ? 'bg-primary/15 text-primary' : 'text-muted hover:text-foreground'}`}>
              Last {value}
            </button>
          ))}
        </div>
        </div>
      </div>
      {state.status === 'loading' && <LoadingState label="Loading measurements…" />}
      {state.status === 'error' && <ErrorState error={state.error} title="Unable to load measurements" onRetry={reload} />}
      {state.status === 'success' && (state.data.length < 2
        ? <EmptyState title="Not enough measurements yet" description="The chart appears after at least two results; new ones arrive live." />
        : (
          <div className="grid gap-4 xl:grid-cols-2">
            <LatencyChart items={state.data.slice(-size)} />
            <PacketLossChart items={state.data.slice(-size)} />
          </div>
        ))}
    </section>
  );
}
