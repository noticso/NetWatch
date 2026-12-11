import { useEffect, useRef } from 'react';

/** Calls `sync` after every WebSocket reconnection (not the first connection) to recover missed events. */
export default function useReconnectSync(connection: number, sync: () => void) {
  const seen = useRef(connection);
  useEffect(() => {
    if (connection > seen.current && seen.current > 0) sync();
    seen.current = connection;
  }, [connection, sync]);
}
