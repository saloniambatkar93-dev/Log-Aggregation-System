import { useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtShort, timeAgo } from "../services/api";
import { useLive, usePolling } from "../services/hooks";
import TrendLine from "../charts/TrendLine";
import DoughnutChart from "../charts/DoughnutChart";
import { LEVEL_COLORS, LEVELS } from "../charts/chartSetup";
import LogDetail from "../components/LogDetail";
import { Empty, ErrorNote, LevelBadge, Panel, StatCard } from "../components/ui";

export default function Overview() {
  const overview = usePolling(api.overview, [], 3000);
  const series = usePolling(() => api.timeseries({ hours: 0.5, bucket_minutes: 1 }), [], 5000);
  const alerts = usePolling(() => api.alerts({ status: "open", page_size: 5 }), [], 5000);
  const { logs: liveLogs } = useLive();
  const [selected, setSelected] = useState(null);
  const o = overview.data;

  return (
    <div className="space-y-4">
      <div><h1 className="text-xl font-semibold">Overview</h1><p className="text-sm text-mist-500">Everything your services are logging, updated live.</p></div>
      <ErrorNote message={overview.error} />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard label="Total logs" value={o?.total ?? "-"} hint={o ? `${o.last_hour.toLocaleString()} in the last hour` : ""} />
        <StatCard label="Errors" value={o?.errors ?? "-"} color={LEVEL_COLORS.ERROR} hint={o ? `${o.last_hour_errors} errors or critical in the last hour` : ""} />
        <StatCard label="Warnings" value={o?.warnings ?? "-"} color={LEVEL_COLORS.WARNING} />
        <StatCard label="Critical events" value={o?.critical ?? "-"} color={LEVEL_COLORS.CRITICAL} hint={o ? `${o.active_alerts} open alerts` : ""} />
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Live activity - last 30 minutes (per minute)" className="lg:col-span-2">
          {series.data ? <TrendLine series={series.data} levels={["WARNING", "ERROR", "CRITICAL"]} showTotal height={250} /> : <Empty>Loading...</Empty>}
        </Panel>
        <Panel title="Logs by level">
          {o ? <DoughnutChart labels={LEVELS} values={LEVELS.map((l) => o.by_level[l])} colors={LEVELS.map((l) => LEVEL_COLORS[l])} height={250} /> : <Empty>Loading...</Empty>}
        </Panel>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Live feed" className="lg:col-span-2" action={<Link to="/logs" className="text-xs text-accent hover:underline">Open Log Explorer</Link>}>
          {liveLogs.length === 0 ? <Empty>Waiting for new logs. Send some to <code className="font-mono">POST /api/v1/ingest</code> or start demo mode.</Empty> : (
            <ul className="max-h-80 overflow-y-auto divide-y divide-ink-700/60 font-mono text-xs">
              {liveLogs.slice(0, 40).map((l) => (
                <li key={l.id} className="flash-in py-1.5 flex gap-3 items-baseline cursor-pointer hover:bg-ink-700/40" onClick={() => api.logById(l.id).then(setSelected)}>
                  <span className="text-mist-500 shrink-0">{fmtShort(l.timestamp)}</span>
                  <span className="shrink-0 w-[70px]"><LevelBadge level={l.level} /></span>
                  <span className="text-mist-300 shrink-0 w-32 truncate">{l.service}</span>
                  <span className="truncate">{l.message}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Panel title="Open alerts" action={<Link to="/alerts" className="text-xs text-accent hover:underline">View all</Link>}>
          {alerts.data?.items?.length ? (
            <ul className="space-y-2">
              {alerts.data.items.map((a) => (
                <li key={a.id} className="border border-ink-700 rounded-md p-2.5">
                  <div className="flex items-center justify-between gap-2"><LevelBadge level={a.severity} /><span className="text-xs text-mist-500">{timeAgo(a.updated_at)}</span></div>
                  <div className="text-sm mt-1.5">{a.title}</div>
                  {a.count > 1 && <div className="text-xs text-mist-500">seen {a.count} times</div>}
                </li>
              ))}
            </ul>
          ) : <Empty>No open alerts.</Empty>}
        </Panel>
      </div>
      <LogDetail log={selected} onClose={() => setSelected(null)} />
    </div>
  );
}
