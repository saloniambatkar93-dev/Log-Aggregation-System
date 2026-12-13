import { useState } from "react";
import { api, timeAgo, fmtTime } from "../services/api";
import { usePolling } from "../services/hooks";
import { Empty, ErrorNote, LevelBadge, Panel, Pagination } from "../components/ui";

const TABS = [["open", "Active"], ["resolved", "History (resolved)"], ["", "All"]];
const LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];
const BLANK = { name: "", kind: "threshold", level: "ERROR", service: "", threshold: 10, window_seconds: 300, severity: "CRITICAL", enabled: true };

export default function Alerts() {
  const [tab, setTab] = useState("open");
  const [page, setPage] = useState(1);
  const [form, setForm] = useState(BLANK);
  const [msg, setMsg] = useState("");
  const alerts = usePolling(() => api.alerts({ status: tab || undefined, page, page_size: 20 }), [tab, page], 4000);
  const rules = usePolling(api.rules, [], 0);
  const act = async (fn, ...a) => { try { await fn(...a); alerts.reload(); rules.reload(); } catch (e) { setMsg(e.message); } };

  const saveRule = async (e) => {
    e.preventDefault();
    try {
      await api.createRule({ ...form, service: form.service || null, threshold: Number(form.threshold), window_seconds: Number(form.window_seconds) });
      setForm(BLANK); setMsg(""); rules.reload();
    } catch (err) { setMsg(err.message); }
  };
  const patchRule = (r, patch) => act(api.updateRule, r.id, { ...r, ...patch });
  const pages = alerts.data ? Math.max(1, Math.ceil(alerts.data.total / alerts.data.page_size)) : 1;

  return (
    <div className="space-y-4">
      <div><h1 className="text-xl font-semibold">Alerts</h1><p className="text-sm text-mist-500">Alerts are created automatically from the rules below. Repeats of the same problem update one alert instead of flooding the list.</p></div>
      <ErrorNote message={alerts.error || msg} />

      <div className="flex gap-2">
        {TABS.map(([k, label]) => <button key={label} className={`btn ${tab === k ? "btn-primary" : ""}`} onClick={() => { setTab(k); setPage(1); }}>{label}</button>)}
      </div>
      <div className="panel overflow-x-auto">
        <table className="w-full min-w-[760px]">
          <thead><tr><th className="th">Severity</th><th className="th">Alert</th><th className="th">Service</th><th className="th">Count</th><th className="th">Status</th><th className="th">Last seen</th><th className="th" /></tr></thead>
          <tbody>
            {alerts.data?.items.map((a) => (
              <tr key={a.id}>
                <td className="td"><LevelBadge level={a.severity} /></td>
                <td className="td"><div>{a.title}</div><div className="text-xs text-mist-500 font-mono max-w-md truncate">{a.message}</div></td>
                <td className="td text-mist-300">{a.service}</td>
                <td className="td tabular-nums">{a.count}</td>
                <td className="td capitalize">{a.status}</td>
                <td className="td text-xs text-mist-500 whitespace-nowrap" title={fmtTime(a.updated_at)}>{timeAgo(a.updated_at)}</td>
                <td className="td whitespace-nowrap text-right">
                  {a.status === "active" && <button className="btn mr-2" onClick={() => act(api.ackAlert, a.id)}>Acknowledge</button>}
                  {a.status !== "resolved" && <button className="btn" onClick={() => act(api.resolveAlert, a.id)}>Resolve</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {alerts.data?.items.length === 0 && <Empty>{tab === "open" ? "No active alerts. Everything looks calm." : "Nothing here yet."}</Empty>}
      </div>
      {alerts.data && <Pagination page={page} pages={pages} total={alerts.data.total} onPage={setPage} />}

      <Panel title="Alert rules">
        <div className="overflow-x-auto"><table className="w-full min-w-[720px]">
          <thead><tr><th className="th">On</th><th className="th">Name</th><th className="th">Type</th><th className="th">Condition</th><th className="th">Severity</th><th className="th" /></tr></thead>
          <tbody>
            {(rules.data || []).map((r) => (
              <tr key={r.id}>
                <td className="td"><input type="checkbox" checked={r.enabled} onChange={(e) => patchRule(r, { enabled: e.target.checked })} aria-label={`Enable ${r.name}`} /></td>
                <td className="td">{r.name}</td>
                <td className="td text-mist-300">{r.kind}</td>
                <td className="td text-xs text-mist-300">
                  {r.kind === "level" ? `any log at ${r.level} or above` : `${r.threshold} ${r.kind === "repeated" ? "identical" : ""} logs at ${r.level}+ within ${r.window_seconds}s`}
                  {r.service ? ` in ${r.service}` : " in any service"}
                </td>
                <td className="td"><LevelBadge level={r.severity} /></td>
                <td className="td text-right">
                  {r.kind !== "level" && <button className="btn mr-2" onClick={() => { const v = window.prompt("New threshold (number of logs)", r.threshold); if (v && Number(v) > 0) patchRule(r, { threshold: Number(v) }); }}>Edit threshold</button>}
                  <button className="btn btn-danger" onClick={() => window.confirm(`Delete rule "${r.name}"?`) && act(api.deleteRule, r.id)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>

        <form onSubmit={saveRule} className="mt-4 grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-2 items-end border-t border-ink-700 pt-4">
          <label className="text-xs text-mist-500 col-span-2">Rule name<input className="input mt-1" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Payment errors spike" /></label>
          <label className="text-xs text-mist-500">Type<select className="input mt-1" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}><option value="level">level</option><option value="threshold">threshold</option><option value="repeated">repeated</option></select></label>
          <label className="text-xs text-mist-500">Min level<select className="input mt-1" value={form.level} onChange={(e) => setForm({ ...form, level: e.target.value })}>{LEVELS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="text-xs text-mist-500">Count<input className="input mt-1" type="number" min="1" value={form.threshold} onChange={(e) => setForm({ ...form, threshold: e.target.value })} /></label>
          <label className="text-xs text-mist-500">Window (sec)<input className="input mt-1" type="number" min="10" value={form.window_seconds} onChange={(e) => setForm({ ...form, window_seconds: e.target.value })} /></label>
          <label className="text-xs text-mist-500">Severity<select className="input mt-1" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>{LEVELS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="text-xs text-mist-500 col-span-2">Service (optional)<input className="input mt-1" value={form.service} onChange={(e) => setForm({ ...form, service: e.target.value })} placeholder="all services" /></label>
          <button className="btn btn-primary col-span-2 md:col-span-1 justify-center" type="submit">Add rule</button>
        </form>
      </Panel>
    </div>
  );
}
