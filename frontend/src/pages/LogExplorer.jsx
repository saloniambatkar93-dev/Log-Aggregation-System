import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, downloadExport, fmtTime } from "../services/api";
import { useDebounced, usePolling } from "../services/hooks";
import { LEVELS, LEVEL_COLORS } from "../charts/chartSetup";
import LogDetail from "../components/LogDetail";
import { Empty, ErrorNote, LevelBadge, Pagination } from "../components/ui";

// <input type="datetime-local"> gives local time; the API wants UTC.
const localToUtc = (v) => (v ? new Date(v).toISOString() : undefined);

export default function LogExplorer() {
  const [params] = useSearchParams();
  const [search, setSearch] = useState(params.get("search") || "");
  const [levels, setLevels] = useState(params.get("level") ? params.get("level").split(",") : []);
  const [service, setService] = useState(params.get("service") || "");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [auto, setAuto] = useState(true);
  const [selected, setSelected] = useState(null);
  const [exportError, setExportError] = useState("");
  const q = useDebounced(search);

  const names = usePolling(api.serviceNames, [], 30000);
  const query = useMemo(() => ({
    search: q || undefined, level: levels, service: service || undefined,
    start: localToUtc(start), end: localToUtc(end), page, page_size: pageSize,
  }), [q, levels, service, start, end, page, pageSize]);

  useEffect(() => setPage(1), [q, levels, service, start, end, pageSize]);
  const result = usePolling(() => api.logs(query), [JSON.stringify(query)], auto ? 5000 : 0);
  const data = result.data;

  const toggle = (l) => setLevels((cur) => (cur.includes(l) ? cur.filter((x) => x !== l) : [...cur, l]));
  const clear = () => { setSearch(""); setLevels([]); setService(""); setStart(""); setEnd(""); };
  const doExport = (fmt) => downloadExport(fmt, { ...query, page: undefined, page_size: undefined, limit: 10000 })
    .then(() => setExportError("")).catch((e) => setExportError(e.message));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-xl font-semibold">Log Explorer</h1><p className="text-sm text-mist-500">Search and filter every log from every service.</p></div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-mist-300"><input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /> Auto-refresh</label>
          <button className="btn" onClick={() => doExport("csv")}>Export CSV</button>
          <button className="btn" onClick={() => doExport("json")}>Export JSON</button>
        </div>
      </div>

      <div className="panel p-4 space-y-3">
        <div className="grid md:grid-cols-4 gap-3">
          <input className="input md:col-span-2" placeholder="Search messages, e.g. timeout, card declined" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search logs" />
          <select className="input" value={service} onChange={(e) => setService(e.target.value)} aria-label="Service">
            <option value="">All services</option>
            {(names.data || []).map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select className="input" value={pageSize} onChange={(e) => setPageSize(Number(e.target.value))} aria-label="Rows per page">
            {[25, 50, 100, 200].map((n) => <option key={n} value={n}>{n} rows</option>)}
          </select>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {LEVELS.map((l) => (
            <button key={l} onClick={() => toggle(l)} aria-pressed={levels.includes(l)}
              className={`text-xs font-mono px-2.5 py-1 rounded border ${levels.includes(l) ? "text-white" : "text-mist-300 border-ink-600 hover:bg-ink-700"}`}
              style={levels.includes(l) ? { background: LEVEL_COLORS[l] + "55", borderColor: LEVEL_COLORS[l] } : undefined}>{l}</button>
          ))}
          <span className="mx-2 text-ink-600">|</span>
          <label className="text-xs text-mist-500">From <input type="datetime-local" className="input !w-auto ml-1" value={start} onChange={(e) => setStart(e.target.value)} /></label>
          <label className="text-xs text-mist-500">To <input type="datetime-local" className="input !w-auto ml-1" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
          <button className="btn ml-auto" onClick={clear}>Clear filters</button>
        </div>
      </div>

      <ErrorNote message={result.error || exportError} />
      <div className="panel overflow-x-auto">
        <table className="w-full min-w-[720px]">
          <thead><tr><th className="th">Time</th><th className="th">Level</th><th className="th">Service</th><th className="th w-full">Message</th></tr></thead>
          <tbody>
            {data?.items.map((l) => (
              <tr key={l.id} className="hover:bg-ink-700/40 cursor-pointer" onClick={() => setSelected(l)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSelected(l)}>
                <td className="td font-mono text-xs text-mist-300 whitespace-nowrap">{fmtTime(l.timestamp)}</td>
                <td className="td"><LevelBadge level={l.level} /></td>
                <td className="td text-mist-300 whitespace-nowrap">{l.service}</td>
                <td className="td font-mono text-xs max-w-0 truncate">{l.message}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {data && data.items.length === 0 && <Empty>No logs match these filters. Try clearing some filters.</Empty>}
        {!data && !result.error && <Empty>Loading...</Empty>}
      </div>
      {data && <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} />}
      <LogDetail log={selected} onClose={() => setSelected(null)} onFilterService={(s) => { setService(s); setSelected(null); }} />
    </div>
  );
}
