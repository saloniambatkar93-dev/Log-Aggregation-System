import { fmtNum } from "../services/api";

export const LEVEL_STYLE = {
  DEBUG: "text-sev-debug bg-sev-debug/10 border-sev-debug/30",
  INFO: "text-sev-info bg-sev-info/10 border-sev-info/30",
  WARNING: "text-sev-warning bg-sev-warning/10 border-sev-warning/30",
  ERROR: "text-sev-error bg-sev-error/10 border-sev-error/30",
  CRITICAL: "text-sev-critical bg-sev-critical/15 border-sev-critical/40",
};

export function LevelBadge({ level }) {
  return <span className={`inline-block text-xs font-mono px-1.5 py-0.5 rounded border ${LEVEL_STYLE[level] || ""}`}>{level}</span>;
}

const HEALTH = {
  healthy: ["bg-emerald-400", "Healthy"], degraded: ["bg-sev-warning", "Degraded"],
  critical: ["bg-sev-critical", "Critical"], silent: ["bg-mist-600", "No recent logs"],
};
export function HealthDot({ health, withLabel = true }) {
  const [color, label] = HEALTH[health] || HEALTH.silent;
  return <span className="inline-flex items-center gap-2 text-sm"><span className={`w-2.5 h-2.5 rounded-full ${color}`} />{withLabel && label}</span>;
}

export function StatCard({ label, value, hint, color }) {
  return (
    <div className="panel p-4">
      <div className="text-sm text-mist-500">{label}</div>
      <div className="text-3xl font-semibold mt-1 tabular-nums" style={color ? { color } : undefined}>{typeof value === "number" ? fmtNum(value) : value}</div>
      {hint && <div className="text-xs text-mist-600 mt-1">{hint}</div>}
    </div>
  );
}

export function Panel({ title, action, children, className = "" }) {
  return (
    <section className={`panel p-4 ${className}`}>
      {(title || action) && <div className="flex items-center justify-between mb-3"><h2 className="text-sm font-medium text-mist-300">{title}</h2>{action}</div>}
      {children}
    </section>
  );
}

export function ErrorNote({ message }) {
  if (!message) return null;
  return <div className="panel border-sev-error/40 text-sev-error text-sm px-4 py-3 mb-4">Could not load data: {message}</div>;
}

export function Empty({ children }) {
  return <div className="text-sm text-mist-500 py-8 text-center">{children}</div>;
}

export function Pagination({ page, pages, total, onPage }) {
  return (
    <div className="flex items-center justify-between text-sm text-mist-500 mt-3">
      <span>{fmtNum(total)} results</span>
      <div className="flex items-center gap-2">
        <button className="btn" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
        <span>Page {page} of {pages}</span>
        <button className="btn" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
      </div>
    </div>
  );
}
