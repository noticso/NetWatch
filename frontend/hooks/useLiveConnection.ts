import { useEffect, useState } from 'react';
import { connectLive, getLiveUrl } from '../api/liveConnection';
import type { LiveStatus } from '../api/liveConnection';

export default function useLiveConnection(): LiveStatus {
  const [status, setStatus] = useState<LiveStatus>('connecting');
  useEffect(() => connectLive(getLiveUrl(window.location.origin), setStatus), []);
  return status;
}
