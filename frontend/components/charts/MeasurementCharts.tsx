import { Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { ICMPMeasurement } from '../../types/history';

const axis = { stroke: 'var(--color-muted)', fontSize: 12, tickLine: false };
const tooltipStyle = { backgroundColor: 'var(--color-surface)', border: '1px solid var(--color-border)', borderRadius: 6, color: 'var(--color-foreground)' };
const timeFormat = new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit' });
const fullFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'short', timeStyle: 'medium' });

/** Expects measurements oldest → newest. */
function toPoints(items: ICMPMeasurement[]) {
  return items.map((item) => ({
    time: Date.parse(item.timestamp),
    min: item.rtt_min, avg: item.rtt_avg, max: item.rtt_max, loss: item.packet_loss,
  }));
}

function ChartFrame({ title, summary, children }: { title: string; summary: string; children: React.ReactElement }) {
  return (
    <figure className="rounded-lg border border-border bg-surface p-4">
      <figcaption className="mb-3 text-sm font-medium">{title}</figcaption>
      <div className="h-56" role="img" aria-label={summary}>
        <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
      </div>
    </figure>
  );
}

export function LatencyChart({ items }: { items: ICMPMeasurement[] }) {
  const points = toPoints(items);
  return (
    <ChartFrame title="Round-trip time (ms)" summary={`Latency over the last ${points.length} measurements: minimum, average and maximum.`}>
      <LineChart data={points} margin={{ top: 4, right: 8, bottom: 0, left: -12 }}>
        <CartesianGrid stroke="var(--color-border)" vertical={false} />
        <XAxis dataKey="time" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={(value: number) => timeFormat.format(value)} {...axis} />
        <YAxis {...axis} />
        <Tooltip contentStyle={tooltipStyle} labelFormatter={(value) => fullFormat.format(Number(value))}
          formatter={(value) => (value == null ? 'no reply' : `${Number(value).toFixed(2)} ms`)} />
        <Line type="linear" dataKey="max" name="Max" stroke="var(--color-warning)" strokeWidth={1} dot={false} connectNulls={false} isAnimationActive={false} />
        <Line type="linear" dataKey="avg" name="Avg" stroke="var(--color-running)" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} isAnimationActive={false} />
        <Line type="linear" dataKey="min" name="Min" stroke="var(--color-success)" strokeWidth={1} dot={false} connectNulls={false} isAnimationActive={false} />
      </LineChart>
    </ChartFrame>
  );
}

export function PacketLossChart({ items }: { items: ICMPMeasurement[] }) {
  const points = toPoints(items);
  return (
    <ChartFrame title="Packet loss (%)" summary={`Packet loss over the last ${points.length} measurements.`}>
      <AreaChart data={points} margin={{ top: 4, right: 8, bottom: 0, left: -12 }}>
        <CartesianGrid stroke="var(--color-border)" vertical={false} />
        <XAxis dataKey="time" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={(value: number) => timeFormat.format(value)} {...axis} />
        <YAxis domain={[0, 100]} {...axis} />
        <Tooltip contentStyle={tooltipStyle} labelFormatter={(value) => fullFormat.format(Number(value))} formatter={(value) => `${Number(value)}%`} />
        <Area type="stepAfter" dataKey="loss" name="Loss" stroke="var(--color-critical)" fill="var(--color-critical)" fillOpacity={0.15} isAnimationActive={false} />
      </AreaChart>
    </ChartFrame>
  );
}
