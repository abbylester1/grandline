// GRANDLINE brand assets. Every mark here is a supplied SVG from public/brand (brand kit); nothing is redrawn.
// Plain <img> keeps each SVG's own aspect ratio; width/height attributes reserve space without distorting it.
/* eslint-disable @next/next/no-img-element */

export type Side = "A" | "B";
export type Role = "navigator" | "trader" | "riskmaster";
export const ROLES: Role[] = ["navigator", "trader", "riskmaster"];
export const ROLE_INFO: Record<Role, { title: string; line: string }> = {
  navigator: { title: "Navigator", line: "Market intelligence. Reads the sea and calls a heading." },
  trader: { title: "Trader", line: "Trade execution. Turns a call into one precise swap." },
  riskmaster: { title: "Riskmaster", line: "Risk management. Can only say no, and often does." },
};
const BASE = "/brand";

export function Logo({ variant = "light", className = "" }: { variant?: "light" | "dark"; className?: string }) {
  const src = variant === "dark" ? `${BASE}/logo/grandline-primary-dark.svg` : `${BASE}/logo/grandline-primary.svg`;
  return <img src={src} width={1200} height={360} alt="GRANDLINE, Agentic Trading Arena" className={`h-auto ${className}`} />;
}

export function Emblem({ className = "", decorative = false }: { className?: string; decorative?: boolean }) {
  return <img src={`${BASE}/logo/grandline-emblem.svg`} width={360} height={360} alt={decorative ? "" : "GRANDLINE emblem"} className={className} />;
}

export function CrewEmblem({ side, className = "", label }: { side: Side; className?: string; label?: string }) {
  return <img src={`${BASE}/crew-emblems/crew-${side.toLowerCase()}-emblem.svg`} width={360} height={360}
    alt={label ? `${label} emblem` : `Crew ${side} emblem`} className={className} />;
}

export function Character({ role, side, className = "" }: { role: Role; side: Side; className?: string }) {
  // Painted portraits (AI-generated, see docs/v2/ASSET-MANIFEST.md); SVG originals stay in characters/.
  return <img src={`${BASE}/art/portrait-${role}-${side.toLowerCase()}.jpg`} width={640} height={800} loading="lazy"
    alt={`${ROLE_INFO[role].title}, Crew ${side}`} className={`gl-frame h-auto ${className}`} />;
}

/** Crew side from a stored emblem value ("crew-a" / "crew-b"); older free-text emblems fall back to A. */
export const sideOf = (emblem: string | null | undefined): Side => (emblem === "crew-b" ? "B" : "A");
/** Faction identity per side (Art Bible v1.0 §5). Storytelling only; says nothing about strategy or safety. */
export const FACTION: Record<Side, string> = { A: "Red Tide", B: "Blue Horizon" };
