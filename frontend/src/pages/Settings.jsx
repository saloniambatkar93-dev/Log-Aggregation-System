import { useEffect, useState } from "react";
import { api, getApiKey, setApiKey } from "../services/api";
import { usePolling } from "../services/hooks";
import { ErrorNote, Panel } from "../components/ui";

const FIELDS = [
  ["error_alert_threshold", "Error burst: number of errors", "Raise an alert when a service logs this many errors inside the window."],
  ["error_alert_window_seconds", "Error burst window (seconds)", "The time window used by the error burst and repeated error rules."],
  ["repeated_alert_threshold", "Repeated error: number of repeats", "Raise an alert when the same error happens this many times in the window."],
  ["stale_minutes", "Service silent after (minutes)", "A service with no logs for this long is shown as silent on the Services page."],
];

export default function Settings() {
  const { data, error, reload } = usePolling(api.settings, [], 0);
  const [vals, setVals] = useState(null);
  const [key, setKey] = useState(getApiKey());
  const [note, setNote] = useState({ kind: "", text: "" });
  useEffect(() => { if (data) setVals(data.values); }, [data]);

  const say = (kind, text) => setNote({ kind, text });
  const save = async () => {
    try {
      const body = Object.fromEntries(Object.entries(vals).map(([k, v]) => [k, Number(v)]));
      await api.saveSettings(body); say("ok", "Settings saved."); reload();
    } catch (e) { say("err", e.message); }
  };
  const purge = async () => {
    if (!window.confirm(`Delete all logs older than ${vals.retention_days} days? This cannot be undone.`)) return;
    try { const r = await api.purge(); say("ok", `Deleted ${r.deleted} logs older than ${r.retention_days} days.`); } catch (e) { say("err", e.message); }
  };
  const testKey = async () => {
    setApiKey(key.trim());
    try { await api.overview(); say("ok", "API key accepted. Saved in this browser."); reload(); } catch (e) { say("err", e.message); }
  };
  const origin = typeof location !== "undefined" ? location.origin : "http://localhost:8000";
  const curl = `curl -X POST ${origin}/api/v1/ingest -H "X-API-Key: <your key>" -H "Content-Type: application/json" -d '{"service":"my-app","level":"ERROR","message":"Something broke"}'`;

  return (
    <div className="space-y-4 max-w-3xl">
      <div><h1 className="text-xl font-semibold">Settings</h1><p className="text-sm text-mist-500">API access, log retention and alert thresholds.</p></div>
      <ErrorNote message={error} />
      {note.text && <div className={`panel px-4 py-3 text-sm ${note.kind === "ok" ? "border-emerald-500/40 text-emerald-300" : "border-sev-error/40 text-sev-error"}`} role="status">{note.text}</div>}

      <Panel title="API configuration">
        <p className="text-sm text-mist-300 mb-3">Applications send logs to <code className="font-mono text-accent">{origin}/api/v1/ingest</code> with the header <code className="font-mono">X-API-Key</code>. The server key is set with the <code className="font-mono">API_KEY</code> environment variable; this page only stores the key your browser uses to talk to the server.</p>
        <div className="flex gap-2"><input className="input font-mono" type="password" value={key} onChange={(e) => setKey(e.target.value)} aria-label="API key" autoComplete="off" /><button className="btn btn-primary" onClick={testKey}>Test and save key</button></div>
        <pre className="font-mono text-xs bg-ink-950 border border-ink-700 rounded-md p-3 mt-3 overflow-x-auto whitespace-pre-wrap break-all">{curl}</pre>
        {data && <p className="text-xs text-mist-500 mt-3">Database: {data.info.database} - Demo mode: {data.info.demo_mode ? "on" : "off"} - Max {data.info.max_batch_size} logs per request</p>}
      </Panel>

      {vals && (<>
        <Panel title="Log retention">
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-sm text-mist-300">Keep logs for (days)<input className="input mt-1 w-40" type="number" min="1" value={vals.retention_days} onChange={(e) => setVals({ ...vals, retention_days: e.target.value })} /></label>
            <button className="btn btn-danger" onClick={purge}>Delete old logs now</button>
          </div>
          <p className="text-xs text-mist-500 mt-2">Older logs are removed automatically once an hour.</p>
        </Panel>
        <Panel title="Alert thresholds">
          <div className="grid sm:grid-cols-2 gap-4">
            {FIELDS.map(([k, label, help]) => (
              <label key={k} className="text-sm text-mist-300">{label}
                <input className="input mt-1" type="number" min="1" value={vals[k]} onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
                <span className="block text-xs text-mist-500 mt-1">{help}</span></label>
            ))}
          </div>
        </Panel>
        <button className="btn btn-primary" onClick={save}>Save settings</button>
      </>)}
    </div>
  );
}
