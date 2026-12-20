import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: "#07060d",
        panel: "#0d0b16",
        "panel-2": "#121020",
        edge: "rgba(255,255,255,0.08)",
        ink: "#f2effa",
        muted: "#9691ab",
        accent: "#a78bfa",
        "accent-2": "#22d3ee",
        danger: "#f87171",
        success: "#34d399",
        warning: "#fbbf24",
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "Helvetica Neue", "Arial", "sans-serif"],
        display: ["Georgia", "Palatino Linotype", "serif"],
        mono: ["Cascadia Code", "Consolas", "SF Mono", "monospace"],
      },
      borderRadius: {
        xl: "0.9rem",
        "2xl": "1.15rem",
      },
      boxShadow: {
        glow: "0 0 40px -12px rgba(167,139,250,0.45)",
        panel: "0 18px 50px -24px rgba(0,0,0,0.8)",
      },
      keyframes: {
        "fade-in": { from: { opacity: "0" }, to: { opacity: "1" } },
        "slide-up": { from: { opacity: "0", transform: "translateY(8px)" }, to: { opacity: "1", transform: "translateY(0)" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
      },
      animation: {
        "fade-in": "fade-in 0.2s ease-out",
        "slide-up": "slide-up 0.25s ease-out",
      },
    },
  },
  plugins: [],
};

export default config;
