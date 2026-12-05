import type { Config } from "tailwindcss";

// Palette from PRD section 12.3. No purple, no neon.
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: { ink: "#151515", parchment: "#F3EBDD", paper: "#FFFDF8", crimson: "#A92B2B", gold: "#C59B50", slate: "#5E646B" },
      fontFamily: {
        // Manga display: bold condensed. Editorial body: serif. Trading data: mono. Licensed web fonts are PENDING (docs/PENDING.md).
        display: ["Impact", "Haettenschweiler", "'Arial Narrow Bold'", "'Franklin Gothic Condensed'", "sans-serif"],
        body: ["Georgia", "'Times New Roman'", "serif"],
        mono: ["ui-monospace", "'SF Mono'", "Menlo", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
