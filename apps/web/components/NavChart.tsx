"use client";
import type { Portfolio } from "@/lib/api";
import { STAGE, type ActionView } from "@/lib/battle";

// Red Tide / Blue Horizon, lightened for the dark arena surface (contrast >= 4.5:1 on --gl-panel-dark).
// Hex mirrors of --gl-crimson-on-dark / --gl-horizon-on-dark: SVG attributes do not resolve CSS var().
const COLORS = ["#E0605A", "#7FA9D6"];

/** NAV (net return %) over rounds for each crew. Hand-rolled SVG: no chart library needed. */
export function NavChart({ series, labels, crewIds = [], actions = [], onInspect }: {
  series: Portfolio[]; labels: string[]; crewIds?: string[]; actions?: ActionView[]; onInspect?: (a: ActionView) => void;
}) {
  const W = 640, H = 260, P = { l: 64, r: 12, t: 12, b: 24 };
  // The y-axis always includes 0% so a crew sitting at break-even is visible against the baseline.
  const pts = series.map((s) => s.snapshots.map((p) => ({ x: p.round, y: p.net_return_pct })));
  const all = pts.flat();
  if (all.length < 2) return <div className="flex h-[260px] items-center justify-center text-sm text-slate">Chart starts after the first round.</div>;
  const xs = all.map((p) => p.x), ys = all.map((p) => p.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1);
  const y0 = Math.min(...ys, 0), y1 = Math.max(...ys, 0), pad = Math.max((y1 - y0) * 0.1, 0.05);
  const sx = (x: number) => P.l + ((x - x0) / (x1 - x0)) * (W - P.l - P.r);
  const sy = (y: number) => P.t + (1 - (y - (y0 - pad)) / (y1 - y0 + 2 * pad)) * (H - P.t - P.b);
  // Drop a tick that would sit on top of 0% (labels overlapped when a crew dipped slightly below break-even).
  const minGap = (y1 - y0) * 0.12;
  const ticks = [0, y0, y1].filter((v, i, a) => a.indexOf(v) === i && (v === 0 || Math.abs(v) > minGap));
  // One glowing marker per on-chain action, pinned to that crew's snapshot for the same round.
  const marks = actions.flatMap((a) => {
    const i = crewIds.indexOf(a.crewId), snap = series[i]?.snapshots.find((p) => p.round === a.round);
    return a.tx && snap ? [{ a, i, x: sx(snap.round) / W * 100, y: sy(snap.net_return_pct) / H * 100 }] : [];
  // Crew B sits a hair right so same-round markers of both crews never stack exactly.
  }).map((m) => (m.i ? { ...m, x: m.x + 0.8 } : m));
  return (
    <div>
      <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Net return by round">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={P.l} x2={W - P.r} y1={sy(t)} y2={sy(t)} stroke={t === 0 ? "#CFC4B2" : "#5E646B88"} strokeDasharray={t === 0 ? "" : "3 4"} />
            <text x={P.l - 6} y={sy(t) + 4} textAnchor="end" fontSize="15" className="num" fill="#CFC4B2">{t.toFixed(2)}%</text>
          </g>
        ))}
        {pts.map((p, i) => (
          <polyline key={i} fill="none" stroke={COLORS[i % 2]} strokeWidth="2.5" points={p.map((q) => `${sx(q.x)},${sy(q.y)}`).join(" ")} />
        ))}
        <text x={W - P.r} y={H - 6} textAnchor="end" fontSize="14" fill="#CFC4B2">round</text>
      </svg>
      {marks.map(({ a, i, x, y }) => (
        <button key={a.actionId} type="button" className={`gl-marker gl-marker--${STAGE[a.stage].tone} gl-marker--${i ? "b" : "a"}`}
          style={{ left: `${x}%`, top: `${y}%` }} onClick={() => onInspect?.(a)}
          aria-label={`${labels[i]}, round ${a.round}: ${STAGE[a.stage].label}. Open transaction`} />))}
      </div>
      <div className="flex gap-4 text-xs">
        {labels.map((l, i) => (<span key={l + i} className="flex items-center gap-1"><i className="inline-block h-0.5 w-5" style={{ background: COLORS[i % 2] }} />{l}</span>))}
      </div>
    </div>
  );
}
