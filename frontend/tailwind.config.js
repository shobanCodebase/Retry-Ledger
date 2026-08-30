export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        // restrained fintech/risk-ops palette -- no gradients, no neon
        ink: "#0f172a",
        panel: "#1e293b",
        border: "#334155",
        accent: "#2563eb",
        danger: "#dc2626",
        warn: "#d97706",
        ok: "#16a34a",
      },
    },
  },
  plugins: [],
}