import { useEffect } from "react";
import { fmtTime } from "../services/api";
import { LevelBadge } from "./ui";

/** Slide-over panel with every detail of one log entry. */
export default function LogDetail({ log, onClose, onFilterService }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  if (!log) return null;
  const rows = [["ID", log.id], ["Event time", fmtTime(log.timestamp)], ["Received", fmtTime(log.received_at)], ["Service", log.service], ["Source", log.source || "-"], ["Fingerprint", log.fingerprint]];
  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-label="Log details">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <aside className="relative w-full max-w-xl bg-ink-900 border-l border-ink-700 p-5 overflow-y-auto">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3"><LevelBadge level={log.level} /><h2 className="font-medium">Log #{log.id}</h2></div>
          <button className="btn" onClick={onClose}>Close</button>
        </div>
        <p className="font-mono text-sm bg-ink-950 border border-ink-700 rounded-md p-3 whitespace-pre-wrap break-words">{log.message}</p>
        <dl className="mt-4 grid grid-cols-[110px_1fr] gap-y-2 text-sm">
          {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-mist-500">{k}</dt><dd className="font-mono break-all">{v}</dd></div>))}
        </dl>
        {log.fields && Object.keys(log.fields).length > 0 && (<>
          <h3 className="text-sm text-mist-300 mt-5 mb-2">Extracted fields</h3>
          <pre className="font-mono text-xs bg-ink-950 border border-ink-700 rounded-md p-3 overflow-x-auto">{JSON.stringify(log.fields, null, 2)}</pre>
        </>)}
        {log.raw && (<>
          <h3 className="text-sm text-mist-300 mt-5 mb-2">Original entry</h3>
          <pre className="font-mono text-xs bg-ink-950 border border-ink-700 rounded-md p-3 overflow-x-auto whitespace-pre-wrap break-all">{log.raw}</pre>
        </>)}
        {onFilterService && <button className="btn mt-5" onClick={() => onFilterService(log.service)}>Show only {log.service}</button>}
      </aside>
    </div>
  );
}
