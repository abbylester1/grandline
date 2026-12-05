"use client";
import { CaptainArt } from "./Captain";

export type PosterData = { crew: string; captain: string; returnPct: number; trades: number; rejected: number; opponent: string; simulated: boolean; battleId: number };

/** Original wanted-style bounty poster. Not derived from any existing franchise artwork. */
export function PosterSVG({ d, id = "poster" }: { d: PosterData; id?: string }) {
  const bounty = Math.max(0, Math.round(d.returnPct * 1000)).toLocaleString("en-US");
  return (
    <svg id={id} xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 840" style={{ width: "100%", height: "auto", display: "block" }} fontFamily="Georgia, serif">
      <rect width="600" height="840" fill="#F3EBDD" />
      <rect x="14" y="14" width="572" height="812" fill="none" stroke="#151515" strokeWidth="6" />
      <rect x="26" y="26" width="548" height="788" fill="none" stroke="#151515" strokeWidth="1.5" />
      <text x="300" y="110" textAnchor="middle" fontFamily="Impact, 'Arial Narrow Bold', sans-serif" fontSize="76" letterSpacing="6" fill="#151515">BOUNTY</text>
      <text x="300" y="150" textAnchor="middle" fontSize="16" letterSpacing="4" fill="#5E646B">CLAIMED IN THE GRANDLINE ARENA</text>
      <rect x="90" y="175" width="420" height="320" fill="#FFFDF8" stroke="#151515" strokeWidth="4" />
      <CaptainArt tint="#151515" box={{ x: 204, y: 180, width: 192, height: 310 }} />
      <text x="300" y="555" textAnchor="middle" fontFamily="Impact, 'Arial Narrow Bold', sans-serif" fontSize="44" letterSpacing="3" fill="#151515">{d.crew.toUpperCase().slice(0, 22)}</text>
      <text x="300" y="590" textAnchor="middle" fontSize="18" fill="#5E646B">Captain {d.captain}</text>
      <line x1="90" x2="510" y1="612" y2="612" stroke="#151515" strokeWidth="2" />
      <text x="300" y="665" textAnchor="middle" fontFamily="ui-monospace, Menlo, monospace" fontSize="42" fill="#A92B2B">{d.returnPct >= 0 ? "+" : ""}{d.returnPct.toFixed(2)}%</text>
      <text x="300" y="692" textAnchor="middle" fontSize="14" letterSpacing="3" fill="#5E646B">NET RETURN {d.simulated ? "(SIMULATED)" : ""}</text>
      <text x="300" y="735" textAnchor="middle" fontFamily="ui-monospace, Menlo, monospace" fontSize="15" fill="#151515">
        {d.trades} trades · {d.rejected} rejected by risk · beat {d.opponent.slice(0, 18)}
      </text>
      <text x="300" y="770" textAnchor="middle" fontFamily="Impact, sans-serif" fontSize="26" letterSpacing="3" fill="#C59B50" stroke="#151515" strokeWidth="0.6">◆ {bounty} BOUNTY POINTS</text>
      <g transform="rotate(-14 470 300)">
        <rect x="360" y="262" width="220" height="64" fill="none" stroke="#A92B2B" strokeWidth="5" />
        <text x="470" y="307" textAnchor="middle" fontFamily="Impact, sans-serif" fontSize="40" letterSpacing="4" fill="#A92B2B">VICTORY</text>
      </g>
      {d.simulated && <text x="300" y="802" textAnchor="middle" fontSize="12" letterSpacing="2" fill="#A92B2B">SIMULATED RESULT · MOCK EXECUTION · NOT ON-CHAIN</text>}
      <text x="300" y="822" textAnchor="middle" fontSize="10" fill="#5E646B">grandline battle #{d.battleId}</text>
    </svg>
  );
}

/** Rasterise an inline SVG to a PNG download. */
export async function downloadPng(svgId: string, filename: string) {
  const svg = document.getElementById(svgId) as SVGSVGElement | null;
  if (!svg) return;
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("width", "600"); clone.setAttribute("height", "840");
  const xml = new XMLSerializer().serializeToString(clone);
  const url = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
  const img = new Image();
  await new Promise<void>((res, rej) => { img.onload = () => res(); img.onerror = () => rej(new Error("render failed")); img.src = url; });
  const c = document.createElement("canvas");
  c.width = 1200; c.height = 1680;
  c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
  URL.revokeObjectURL(url);
  const a = document.createElement("a");
  a.download = filename; a.href = c.toDataURL("image/png"); a.click();
}
