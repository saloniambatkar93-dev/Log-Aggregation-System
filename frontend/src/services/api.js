// All communication with the backend lives here. Components never call fetch() directly.
const BASE = "/api/v1";
const DEFAULT_KEY = import.meta.env.VITE_API_KEY || "demo-api-key-change-me";

export const getApiKey = () => localStorage.getItem("lagg_api_key") || DEFAULT_KEY;
export const setApiKey = (k) => localStorage.setItem("lagg_api_key", k);

export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

function toQuery(params = {}) {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v === undefined || v === null || v === "") return;
    if (Array.isArray(v)) v.forEach((x) => q.append(k, x));
    else q.append(k, v);
  });
  const s = q.toString();
  return s ? `?${s}` : "";
}

async function request(path, { method = "GET", params, body } = {}) {
  const res = await fetch(`${BASE}${path}${toQuery(params)}`, {
    method,
    headers: { "X-API-Key": getApiKey(), ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail || j); } catch { /* ignore */ }
    throw new ApiError(res.status, res.status === 401 ? "Invalid API key. Set it on the Settings page." : msg);
  }
  return res.status === 204 ? null : res.json();
}

export const api = {
  overview: () => request("/stats/overview"),
  timeseries: (p) => request("/stats/timeseries", { params: p }),
  serviceStats: () => request("/stats/services"),
  serviceNames: () => request("/services/names"),
  topErrors: (p) => request("/stats/top-errors", { params: p }),
  errorDistribution: () => request("/stats/error-distribution"),
  anomalies: () => request("/stats/anomalies"),
  logs: (p) => request("/logs", { params: p }),
  logById: (id) => request(`/logs/${id}`),
  alerts: (p) => request("/alerts", { params: p }),
  ackAlert: (id) => request(`/alerts/${id}/acknowledge`, { method: "POST" }),
  resolveAlert: (id) => request(`/alerts/${id}/resolve`, { method: "POST" }),
  rules: () => request("/alert-rules"),
  createRule: (b) => request("/alert-rules", { method: "POST", body: b }),
  updateRule: (id, b) => request(`/alert-rules/${id}`, { method: "PUT", body: b }),
  deleteRule: (id) => request(`/alert-rules/${id}`, { method: "DELETE" }),
  settings: () => request("/settings"),
  saveSettings: (b) => request("/settings", { method: "PUT", body: b }),
  purge: () => request("/settings/purge", { method: "POST" }),
  health: () => fetch("/health").then((r) => r.json()),
};

// Download an export file (needs the API key header, so a plain <a href> would not work).
export async function downloadExport(format, params) {
  const res = await fetch(`${BASE}/logs/export${toQuery({ ...params, format })}`, { headers: { "X-API-Key": getApiKey() } });
  if (!res.ok) throw new ApiError(res.status, "Export failed");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = `logs.${format}`; a.click();
  URL.revokeObjectURL(url);
}

export function wsUrl() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws/logs?api_key=${encodeURIComponent(getApiKey())}`;
}

// The backend stores UTC. Timestamps without a "Z" are treated as UTC and shown in local time.
export const toDate = (s) => new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + "Z");
export const fmtTime = (s) => toDate(s).toLocaleString([], { month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
export const fmtShort = (s) => toDate(s).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
export const fmtNum = (n) => (n ?? 0).toLocaleString();
export function timeAgo(s) {
  if (!s) return "never";
  const sec = Math.max(0, Math.round((Date.now() - toDate(s).getTime()) / 1000));
  if (sec < 60) return `${sec}s ago`;
  if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
  if (sec < 86400) return `${Math.floor(sec / 3600)}h ago`;
  return `${Math.floor(sec / 86400)}d ago`;
}
