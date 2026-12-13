import { ArcElement, BarElement, CategoryScale, Chart, Filler, Legend, LineElement, LinearScale, PointElement, Tooltip } from "chart.js";

Chart.register(ArcElement, BarElement, CategoryScale, Filler, Legend, LineElement, LinearScale, PointElement, Tooltip);
Chart.defaults.color = "#7f8da6";
Chart.defaults.font.family = '"IBM Plex Sans", system-ui, sans-serif';
Chart.defaults.borderColor = "#1b2538";
Chart.defaults.animation = false;  // live charts refresh every few seconds; animation would flicker

export const LEVEL_COLORS = { DEBUG: "#8391a9", INFO: "#5ba4ff", WARNING: "#f2b84b", ERROR: "#ff6b6b", CRITICAL: "#e0409a" };
export const LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];
export const PALETTE = ["#5ba4ff", "#f2b84b", "#4fd1a5", "#e0409a", "#a78bfa", "#ff9f5a", "#8391a9"];

export const baseOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { labels: { boxWidth: 10, boxHeight: 10 } }, tooltip: { mode: "index", intersect: false } },
  scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } }, y: { beginAtZero: true, ticks: { precision: 0 } } },
};
