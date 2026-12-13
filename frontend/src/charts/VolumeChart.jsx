import { Bar } from "react-chartjs-2";
import { baseOptions, LEVEL_COLORS, LEVELS } from "./chartSetup";
import { toDate } from "../services/api";

/** Stacked bars: how many logs per time bucket, coloured by level. */
export default function VolumeChart({ series, withSeconds = false, height = 260 }) {
  const fmt = (t) => toDate(t).toLocaleString([], withSeconds ? { hour: "2-digit", minute: "2-digit", hour12: false }
    : { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
  const data = {
    labels: series.map((b) => fmt(b.time)),
    datasets: LEVELS.map((l) => ({ label: l, data: series.map((b) => b[l]), backgroundColor: LEVEL_COLORS[l], stack: "s", borderWidth: 0 })),
  };
  const options = { ...baseOptions, scales: { x: { ...baseOptions.scales.x, stacked: true }, y: { ...baseOptions.scales.y, stacked: true } } };
  return <div style={{ height }}><Bar data={data} options={options} /></div>;
}
