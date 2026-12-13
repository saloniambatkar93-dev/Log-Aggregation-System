import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../services/api";
import { useLive, usePolling } from "../services/hooks";

const NAV = [
  ["/", "Overview"], ["/logs", "Log Explorer"], ["/services", "Services"],
  ["/alerts", "Alerts"], ["/analytics", "Analytics"], ["/settings", "Settings"],
];

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { connected } = useLive();
  const { data } = usePolling(api.overview, [], 5000);
  const alerts = data?.active_alerts ?? 0;

  const link = ({ isActive }) =>
    `flex items-center justify-between px-3 py-2 rounded-md text-sm ${isActive ? "bg-ink-700 text-white" : "text-mist-300 hover:bg-ink-800"}`;

  return (
    <div className="h-full flex flex-col md:flex-row">
      <header className="md:hidden flex items-center justify-between px-4 py-3 border-b border-ink-700 bg-ink-900">
        <span className="font-semibold">Log Aggregation</span>
        <button className="btn" onClick={() => setOpen(!open)} aria-expanded={open}>Menu</button>
      </header>
      <nav className={`${open ? "block" : "hidden"} md:flex md:flex-col w-full md:w-60 shrink-0 bg-ink-900 border-r border-ink-700 p-3`}>
        <div className="hidden md:block px-3 py-3 mb-2">
          <div className="font-semibold text-lg leading-tight">Log Aggregation</div>
          <div className="text-xs text-mist-500">Collect, search, alert</div>
        </div>
        <div className="space-y-1" onClick={() => setOpen(false)}>
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"} className={link}>
              {label}
              {label === "Alerts" && alerts > 0 && <span className="text-xs bg-sev-critical/20 text-sev-critical rounded-full px-2 py-0.5">{alerts}</span>}
            </NavLink>
          ))}
        </div>
        <div className="mt-auto px-3 py-3 text-xs text-mist-500 flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full ${connected ? "bg-emerald-400" : "bg-mist-600"}`} />
          {connected ? "Live stream connected" : "Live stream offline - retrying"}
        </div>
      </nav>
      <main className="flex-1 overflow-y-auto p-4 md:p-6"><Outlet /></main>
    </div>
  );
}
