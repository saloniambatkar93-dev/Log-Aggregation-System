/** Palette: deep ink background, cool grey text, one blue accent. Severity colours are fixed meaning. */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#090d15", 900: "#0d1320", 800: "#131b2b", 700: "#1b2538", 600: "#27344c" },
        mist: { 100: "#e4eaf4", 300: "#b3bfd3", 500: "#7f8da6", 600: "#5f6d86" },
        accent: { DEFAULT: "#5ba4ff", dim: "#2f5f9e" },
        sev: { debug: "#8391a9", info: "#5ba4ff", warning: "#f2b84b", error: "#ff6b6b", critical: "#e0409a" },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', "system-ui", "Segoe UI", "sans-serif"],
        mono: ['"IBM Plex Mono"', "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
