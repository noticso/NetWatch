import { CircleCheck, CircleHelp, CircleX } from 'lucide-react';
import type { ApiHealthStatus } from '../hooks/useApiHealth';

const states = {
  checking: { label: 'Checking…', icon: CircleHelp, color: 'text-muted' },
  reachable: { label: 'Reachable', icon: CircleCheck, color: 'text-success' },
  unavailable: { label: 'Unavailable', icon: CircleX, color: 'text-critical' },
};

export default function ApiHealthIndicator({ status }: { status: ApiHealthStatus }) {
  const { label, icon: Icon, color } = states[status];
  return (
    <span role="status" className={`inline-flex items-center gap-2 ${color}`}
      title="API reachability only. Database and monitoring health are not checked. Updated every 30 seconds.">
      <Icon size={14} aria-hidden="true" />REST API: {label}
    </span>
  );
}
