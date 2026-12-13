import { useState } from "react";
import { api, fmtNum, timeAgo } from "../services/api";
import { usePolling } from "../services/hooks";
import VolumeChart from "../charts/VolumeChart";
import TrendLine from "../charts/TrendLine";
import DoughnutChart from "../charts/DoughnutChart";
import ServiceBar from "../charts/ServiceBar";
import { Empty, ErrorNote, LevelBadge, Panel, StatCard } from "../components/ui";
import { LEVEL_COLORS } from "../charts/chartSetup";

const RANGES = [["Last 6 hours", 6, 10], ["Last 24 hours", 24, 30], ["Last 3 days", 72, 120], ["Last 7 days", 168, 240]];

export default function Analytics() {
  const [ri, setRi] = useState(1);
  const [, hours, bucket] = RANGES[ri];
  const series = usePolling(() => api.timeseries({ hours, bucket_minutes: bucket }), [ri], 10000);
  const o = usePolling(api.overview, [], 10000);
  const services = usePolling(api.serviceStats, [], 10000);
  const top = usePolling(() => api.topErrors({ limit: 10 }), [], 10000);
  const dist = usePolling(api.errorDistribution, [], 10000);
  const anomalies = usePolling(api.anomalies, [], 10000);
  const a = anomalies.data;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-xl font-semibold">Analytics</h1><p className="text-sm text-mist-500">Trends, comparisons and the errors that keep coming back.</p></div>
        <select className="input !w-auto" value={ri} onChange={(e) => setRi(Number(e.target.value))} aria-label="Time range">{RANGES.map(([l], i) => <option key={l} value={i}>{l}</option>)}</select>
      </div>
      <ErrorNote message={series.error || o.error} />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard label="Total logs" value={o.data?.total ?? "-"} />
        <StatCard label="Errors" value={o.data?.errors ?? "-"} color={LEVEL_COLORS.ERROR} />
        <StatCard label="Warnings" value={o.data?.warnings ?? "-"} color={LEVEL_COLORS.WARNING} />
        <StatCard label="Critical" value={o.data?.critical ?? "-"} color={LEVEL_COLORS.CRITICAL} />
      </div>

      <Panel title="Log volume over time">{series.data ? <VolumeChart series={series.data} /> : <Empty>Loading...</Empty>}</Panel>

      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="Error trend (ERROR and CRITICAL)">{series.data ? <TrendLine series={series.data} /> : <Empty>Loading...</Empty>}</Panel>
        <Panel title="Where errors come from">
          {dist.data?.by_service.length ? <DoughnutChart labels={dist.data.by_service.map((d) => d.service)} values={dist.data.by_service.map((d) => d.count)} /> : <Empty>No errors recorded.</Empty>}
        </Panel>
      </div>

      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="Service comparison">{services.data?.length ? <ServiceBar services={services.data} /> : <Empty>No data.</Empty>}</Panel>
        <Panel title="Volume anomaly check" action={a && <span className="text-xs text-mist-500">baseline {a.baseline_mean} logs / {a.bucket_minutes} min</span>}>
          {a?.anomalies.length ? (
            <ul className="space-y-2">{a.anomalies.map((x) => (
              <li key={x.time} className="border border-sev-warning/40 bg-sev-warning/5 rounded-md p-3 text-sm">
                <b>Unusual spike:</b> {fmtNum(x.count)} logs in 5 minutes ({timeAgo(x.time)}), {x.z_score} standard deviations above normal.
              </li>))}</ul>
          ) : <p className="text-sm text-mist-300">No unusual spikes in the last 15 minutes. Each recent 5-minute bucket is compared with the average of the earlier hours; a spike is flagged when it is far above normal.</p>}
        </Panel>
      </div>

      <Panel title="Most frequent errors">
        {top.data?.length ? (
          <div className="overflow-x-auto"><table className="w-full min-w-[640px]">
            <thead><tr><th className="th">Count</th><th className="th">Level</th><th className="th">Service</th><th className="th w-full">Example message</th><th className="th">Last seen</th></tr></thead>
            <tbody>{top.data.map((e) => (
              <tr key={e.fingerprint}>
                <td className="td tabular-nums font-semibold">{fmtNum(e.count)}</td><td className="td"><LevelBadge level={e.level} /></td>
                <td className="td text-mist-300 whitespace-nowrap">{e.service}</td><td className="td font-mono text-xs">{e.message}</td>
                <td className="td text-xs text-mist-500 whitespace-nowrap">{timeAgo(e.last_seen)}</td>
              </tr>))}</tbody>
          </table></div>
        ) : <Empty>No errors recorded yet.</Empty>}
      </Panel>
    </div>
  );
}
