import { Bar } from "react-chartjs-2";
import { baseOptions, LEVEL_COLORS } from "./chartSetup";

/** Compare services side by side: other logs / warnings / errors / critical, stacked. */
export default function ServiceBar({ services, height = 260 }) {
  const other = (s) => s.total - s.warnings - s.errors - s.critical;
  const data = {
    labels: services.map((s) => s.service),
    datasets: [
      { label: "Other", data: services.map(other), backgroundColor: "#2b3b57" },
      { label: "WARNING", data: services.map((s) => s.warnings), backgroundColor: LEVEL_COLORS.WARNING },
      { label: "ERROR", data: services.map((s) => s.errors), backgroundColor: LEVEL_COLORS.ERROR },
      { label: "CRITICAL", data: services.map((s) => s.critical), backgroundColor: LEVEL_COLORS.CRITICAL },
    ].map((d) => ({ ...d, stack: "s", borderWidth: 0 })),
  };
  const options = { ...baseOptions, indexAxis: "y", scales: { x: { ...baseOptions.scales.y, stacked: true }, y: { grid: { display: false }, stacked: true } } };
  return <div style={{ height }}><Bar data={data} options={options} /></div>;
}
