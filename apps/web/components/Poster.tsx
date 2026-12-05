"use client";
// Raw colours on purpose: this SVG is serialized and rasterized to PNG, where CSS variables do not resolve.
import type { Side } from "./Brand";

export type PosterData = {
  crew: string; captain: string; side: Side; returnPct: number; trades: number; rejected: number; opponent: string;
  simulated: boolean; battleId: number;
};

const D = "Bebas Neue, Impact, sans-serif", E = "Noto Serif, Georgia, serif", U = "Inter, Arial, sans-serif", M = "IBM Plex Mono, monospace";

/** Bounty poster built on the brand kit's poster template (public/brand/poster/bounty-poster-template.svg):
 *  same 900x1200 frame, layout and type; the template's bracketed placeholders are filled with verified battle data. */
export function PosterSVG({ d, id = "poster" }: { d: PosterData; id?: string }) {
  const bounty = Math.max(0, Math.round(d.returnPct * 1000)).toLocaleString("en-US");
  const clip = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
  return (
    <svg id={id} xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1200" role="img"
      aria-label={`Bounty poster: ${d.crew}, ${d.returnPct.toFixed(2)}% net return`} style={{ width: "100%", height: "auto", display: "block" }}>
      <rect width="900" height="1200" fill="#F3EBDD" />
      <rect x="28" y="28" width="844" height="1144" fill="none" stroke="#151515" strokeWidth="10" />
      <path d="M45 270 Q450 220 855 270" stroke="#A92B2B" strokeWidth="10" fill="none" />
      <text x="450" y="110" textAnchor="middle" fontFamily={D} fontSize="72" letterSpacing="5" fill="#151515">GRANDLINE</text>
      <text x="450" y="160" textAnchor="middle" fontFamily={E} fontSize="24" letterSpacing="7" fill="#38332E">AGENTIC TRADING ARENA</text>
      <text x="450" y="235" textAnchor="middle" fontFamily={D} fontSize="54" letterSpacing="4" fill="#A92B2B">BOUNTY CLAIMED</text>
      <circle cx="450" cy="540" r="210" fill="#E7D9C4" stroke="#151515" strokeWidth="8" />
      <image href={`/brand/crew-emblems/crew-${d.side.toLowerCase()}-emblem.svg`} x="300" y="390" width="300" height="300" />
      <text x="450" y="850" textAnchor="middle" fontFamily={D} fontSize="58" fill="#151515">{clip(d.captain.toUpperCase(), 24)}</text>
      <text x="450" y="900" textAnchor="middle" fontFamily={E} fontSize="26" letterSpacing="4" fill="#5E646B">{clip(d.crew.toUpperCase(), 30)}</text>
      <text x="450" y="1010" textAnchor="middle" fontFamily={D} fontSize="76" fill="#A92B2B">{d.returnPct >= 0 ? "+" : ""}{d.returnPct.toFixed(2)}%</text>
      <text x="450" y="1060" textAnchor="middle" fontFamily={U} fontSize="22" letterSpacing="3" fill="#151515">
        NET PORTFOLIO RETURN{d.simulated ? " (SIMULATED)" : ""}
      </text>
      <text x="450" y="1095" textAnchor="middle" fontFamily={M} fontSize="17" fill="#38332E">
        {d.trades} trades · {d.rejected} risk rejections · beat {clip(d.opponent, 18)} · {bounty} bounty
      </text>
      <text x="450" y="1135" textAnchor="middle" fontFamily={E} fontSize="22" fill="#38332E">RULE THE MARKET. EARN YOUR BOUNTY.</text>
      {d.simulated && <text x="450" y="1160" textAnchor="middle" fontFamily={U} fontSize="13" letterSpacing="2" fill="#A92B2B">MOCK EXECUTION · NOT ON-CHAIN · BATTLE #{d.battleId}</text>}
      <g transform="rotate(-12 720 330)">
        <rect x="600" y="296" width="240" height="70" fill="none" stroke="#A92B2B" strokeWidth="6" />
        <text x="720" y="350" textAnchor="middle" fontFamily={D} fontSize="50" letterSpacing="4" fill="#A92B2B">VICTORY</text>
      </g>
    </svg>
  );
}

async function toDataUrl(url: string): Promise<string> {
  const text = await (await fetch(url)).text();
  return `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(text)))}`;
}

/** Rasterise the poster to PNG. An SVG drawn into a canvas cannot load external files, so images are inlined first. */
export async function downloadPng(svgId: string, filename: string) {
  const svg = document.getElementById(svgId) as SVGSVGElement | null;
  if (!svg) return;
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("width", "900"); clone.setAttribute("height", "1200");
  await Promise.all([...clone.querySelectorAll("image")].map(async (im) => {
    const href = im.getAttribute("href");
    if (href && !href.startsWith("data:")) im.setAttribute("href", await toDataUrl(href));
  }));
  const xml = new XMLSerializer().serializeToString(clone);
  const url = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
  const img = new Image();
  await new Promise<void>((res, rej) => { img.onload = () => res(); img.onerror = () => rej(new Error("render failed")); img.src = url; });
  const c = document.createElement("canvas");
  c.width = 1800; c.height = 2400;
  c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
  URL.revokeObjectURL(url);
  const a = document.createElement("a");
  a.download = filename; a.href = c.toDataURL("image/png"); a.click();
}
