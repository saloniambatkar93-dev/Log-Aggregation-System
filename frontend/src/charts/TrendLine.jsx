import { Line } from "react-chartjs-2";
import { baseOptions, LEVEL_COLORS } from "./chartSetup";
import { toDate } from "../services/api";

/** Lines for chosen levels (e.g. error trend). `levels` is an array like ["ERROR","CRITICAL"]. */
export default function TrendLine({ series, levels = ["ERROR", "CRITICAL"], height = 240, showTotal = false }) {
  const label = (t) => toDate(t).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
  const datasets = levels.map((l) => ({
    label: l, data: series.map((b) => b[l]), borderColor: LEVEL_COLORS[l], backgroundColor: LEVEL_COLORS[l] + "33",
    fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2,
  }));
  if (showTotal) datasets.unshift({ label: "TOTAL", data: series.map((b) => b.total), borderColor: "#b3bfd3", fill: false, tension: 0.3, pointRadius: 0, borderWidth: 1.5 });
  return <div style={{ height }}><Line data={{ labels: series.map((b) => label(b.time)), datasets }} options={baseOptions} /></div>;
}
