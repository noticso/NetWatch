import { Radio, Unplug, LoaderCircle } from 'lucide-react';
import type { LiveStatus } from '../api/liveConnection';

const states = {
  connecting: { label: 'Connecting…', icon: LoaderCircle, color: 'text-muted' },
  connected: { label: 'Connected', icon: Radio, color: 'text-success' },
  reconnecting: { label: 'Reconnecting…', icon: Unplug, color: 'text-warning' },
};

export default function LiveIndicator({ status }: { status: LiveStatus }) {
  const { label, icon: Icon, color } = states[status];
  return (
    <span role="status" className={`inline-flex items-center gap-2 ${color}`}
      title="WebSocket connection status. Notification events refresh the unread count; other live data is not integrated yet.">
      <Icon size={14} aria-hidden="true" />Live updates: {label}
    </span>
  );
}
