import { Link } from "react-router-dom";
import { api, fmtNum, timeAgo } from "../services/api";
import { usePolling } from "../services/hooks";
import { Empty, ErrorNote, HealthDot, Panel } from "../components/ui";
import ServiceBar from "../charts/ServiceBar";

export default function Services() {
  const { data, error } = usePolling(api.serviceStats, [], 5000);
  const counts = (data || []).reduce((a, s) => ({ ...a, [s.health]: (a[s.health] || 0) + 1 }), {});

  return (
    <div className="space-y-4">
      <div><h1 className="text-xl font-semibold">Services</h1>
        <p className="text-sm text-mist-500">Every application that has sent logs. Health uses the last 15 minutes of activity.</p></div>
      <ErrorNote message={error} />
      {data && (
        <div className="flex flex-wrap gap-4 text-sm text-mist-300">
          {["healthy", "degraded", "critical", "silent"].map((h) => <span key={h} className="flex items-center gap-2"><HealthDot health={h} withLabel={false} />{counts[h] || 0} {h === "silent" ? "silent" : h}</span>)}
        </div>
      )}
      {data && data.length === 0 && <Empty>No services yet. Send your first log to <code className="font-mono">POST /api/v1/ingest</code>.</Empty>}
      <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
        {(data || []).map((s) => (
          <Link key={s.service} to={`/logs?service=${encodeURIComponent(s.service)}`} className="panel p-4 hover:border-accent-dim block">
            <div className="flex items-center justify-between"><h3 className="font-medium">{s.service}</h3><HealthDot health={s.health} /></div>
            <div className="grid grid-cols-4 gap-2 mt-4 text-center">
              {[["Total", s.total, ""], ["Warn", s.warnings, "#f2b84b"], ["Error", s.errors, "#ff6b6b"], ["Crit", s.critical, "#e0409a"]].map(([k, v, c]) => (
                <div key={k}><div className="text-lg font-semibold tabular-nums" style={c ? { color: c } : undefined}>{fmtNum(v)}</div><div className="text-xs text-mist-500">{k}</div></div>
              ))}
            </div>
            <div className="text-xs text-mist-500 mt-3">Last log {timeAgo(s.last_seen)} - {s.recent_errors} errors of {s.recent_total} in the last 15 min</div>
          </Link>
        ))}
      </div>
      {data && data.length > 0 && <Panel title="Service comparison"><ServiceBar services={data} height={Math.max(200, data.length * 48)} /></Panel>}
    </div>
  );
}
