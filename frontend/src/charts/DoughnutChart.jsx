import { Doughnut } from "react-chartjs-2";
import { PALETTE } from "./chartSetup";

export default function DoughnutChart({ labels, values, colors, height = 240 }) {
  const data = { labels, datasets: [{ data: values, backgroundColor: colors || labels.map((_, i) => PALETTE[i % PALETTE.length]), borderColor: "#131b2b", borderWidth: 2 }] };
  const options = { responsive: true, maintainAspectRatio: false, cutout: "62%", plugins: { legend: { position: "right", labels: { boxWidth: 10, boxHeight: 10 } } } };
  return <div style={{ height }}><Doughnut data={data} options={options} /></div>;
}
