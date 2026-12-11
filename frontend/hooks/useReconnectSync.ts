import { useEffect, useRef } from 'react';

/** Calls `sync` whenever the live channel reconnects after an outage, to recover missed events. */
export default function useReconnectSync(connection: number, sync: () => void) {
  const seen = useRef(connection);
  useEffect(() => {
    if (connection > seen.current) sync();
    seen.current = connection;
  }, [connection, sync]);
}
