export type LiveStatus = 'connecting' | 'connected' | 'reconnecting';

export function getLiveUrl(origin: string): string {
  const url = new URL('/backend-api/ws', origin);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  return url.href;
}

// One instance is owned by the shared dashboard layout, not by each page.
export function connectLive(url: string, onStatus: (status: LiveStatus) => void): () => void {
  let stopped = false;
  let socket: WebSocket | undefined;
  let retryDelay = 1000;
  let retryTimer: ReturnType<typeof setTimeout> | undefined;
  let connectionTimer: ReturnType<typeof setTimeout> | undefined;

  function retry() {
    if (stopped) return;
    onStatus('reconnecting');
    retryTimer = setTimeout(connect, retryDelay);
    retryDelay = Math.min(retryDelay * 2, 30000);
  }

  function connect() {
    if (stopped) return;
    let current: WebSocket;
    try {
      current = new WebSocket(url);
      socket = current;
    } catch {
      retry();
      return;
    }

    let finished = false;
    function disconnected() {
      if (finished || stopped) return;
      finished = true;
      clearTimeout(connectionTimer);
      current.onopen = null;
      current.onclose = null;
      current.onerror = null;
      current.close();
      retry();
    }

    current.onopen = () => {
      if (stopped || finished) return;
      clearTimeout(connectionTimer);
      retryDelay = 1000;
      onStatus('connected');
    };
    current.onclose = disconnected;
    current.onerror = disconnected;
    connectionTimer = setTimeout(disconnected, 10000);
  }

  onStatus('connecting');
  // Deferring creation avoids opening a socket during React StrictMode's probe.
  retryTimer = setTimeout(connect, 0);

  return () => {
    stopped = true;
    clearTimeout(retryTimer);
    clearTimeout(connectionTimer);
    if (socket) {
      socket.onopen = null;
      socket.onclose = null;
      socket.onerror = null;
      socket.close();
    }
  };
}
