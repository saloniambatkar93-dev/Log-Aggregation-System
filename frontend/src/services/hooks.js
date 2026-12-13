import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { wsUrl } from "./api";

/** Run an async loader now and then every `ms` milliseconds. Returns {data, error, loading, reload}. */
export function usePolling(loader, deps = [], ms = 5000) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const ref = useRef(loader);
  ref.current = loader;
  const reload = useCallback(async () => {
    try {
      const data = await ref.current();
      setState({ data, error: null, loading: false });
    } catch (e) {
      setState((s) => ({ ...s, error: e.message, loading: false }));
    }
  }, []);
  useEffect(() => {
    let alive = true;
    const run = () => alive && reload();
    run();
    const id = ms ? setInterval(run, ms) : null;
    return () => { alive = false; if (id) clearInterval(id); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, ms]);
  return { ...state, reload };
}

export function useDebounced(value, delay = 350) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), delay); return () => clearTimeout(t); }, [value, delay]);
  return v;
}

// ---- one shared WebSocket for the whole app -------------------------------------------------
export const LiveContext = createContext({ logs: [], alerts: [], connected: false });
export const useLive = () => useContext(LiveContext);

export function useLiveStream(max = 200) {
  const [logs, setLogs] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let ws, timer, closed = false;
    const connect = () => {
      ws = new WebSocket(wsUrl());
      ws.onopen = () => setConnected(true);
      ws.onclose = () => { setConnected(false); if (!closed) timer = setTimeout(connect, 3000); };
      ws.onerror = () => ws.close();
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "log") setLogs((p) => [msg.data, ...p].slice(0, max));
          if (msg.type === "alert") setAlerts((p) => [msg.data, ...p].slice(0, 50));
        } catch { /* ignore bad frame */ }
      };
    };
    connect();
    return () => { closed = true; clearTimeout(timer); ws && ws.close(); };
  }, [max]);

  return { logs, alerts, connected };
}
