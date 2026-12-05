import type { Config } from "tailwindcss";
import tokens from "./brand/brand-tokens.json";

// Brand tokens are centralized in brand/brand-tokens.json (from the GRANDLINE brand kit). No purple, no neon.
const c = tokens.colors;

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: c.ink, parchment: c.parchment, paper: c.paper, crimson: c.crimson, gold: c.gold, slate: c.slate,
        "muted-ink": c.muted_ink, line: c.line,
        // Art Bible v1.0 additions: Blue Horizon faction colour and conventional up/down data colours.
        horizon: { DEFAULT: "#1F4E79", light: "#7FA9D6" }, up: { DEFAULT: "#1E7A4A", dark: "#5BC48A" }, down: { DEFAULT: "#B3261E", dark: "#F07167" },
      },
      fontFamily: {
        // CSS variables come from next/font in app/layout.tsx; fallbacks match the brand kit.
        display: ["var(--font-display)", "Impact", "sans-serif"],
        body: ["var(--font-editorial)", "Georgia", "serif"],
        ui: ["var(--font-ui)", "Arial", "sans-serif"],
        mono: ["var(--font-numeric)", "SFMono-Regular", "monospace"],
      },
      borderRadius: { sm: tokens.radius.sm, md: tokens.radius.md, lg: tokens.radius.lg },
    },
  },
  plugins: [],
} satisfies Config;
