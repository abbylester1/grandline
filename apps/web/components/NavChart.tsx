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
  const W = 640, H = 320, P = { l: 70, r: 92, t: 16, b: 44 };
  // The y-axis always includes 0% so a crew sitting at break-even is visible against the baseline.
  // One point per round (a halted crew keeps re-reporting its last round), then cut the dead tail where nothing moves.
  const full = series.map((s) => [...new Map(s.snapshots.map((p) => [p.round, { x: p.round, y: p.net_return_pct }])).values()].sort((a, b) => a.x - b.x));
  const lastMove = Math.max(0, ...full.map((p) => p.reduce((m, q, k) => (k && q.y !== p[k - 1].y ? q.x : m), 0)));
  const maxRound = Math.max(0, ...full.flat().map((q) => q.x));
  const cap = Math.min(maxRound, lastMove + Math.max(3, Math.ceil(lastMove * 0.2)));
  const pts = full.map((p) => p.filter((q) => q.x <= cap));
  const all = pts.flat();
  if (all.length < 2) return <div className="flex h-[260px] items-center justify-center text-sm text-slate">Chart starts after the first round.</div>;
  const xs = all.map((p) => p.x), ys = all.map((p) => p.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1);
  const idle = maxRound > cap; // rounds after the chart where no crew moved
  const y0 = Math.min(...ys, 0), y1 = Math.max(...ys, 0), pad = Math.max((y1 - y0) * 0.12, 0.05);
  const lo = y0 - pad, hi = y1 + pad;
  const sx = (x: number) => P.l + ((x - x0) / (x1 - x0)) * (W - P.l - P.r);
  const sy = (y: number) => P.t + (1 - (y - lo) / (hi - lo)) * (H - P.t - P.b);
  // Round-number gridlines (about 4), always with 0%.
  const raw = (hi - lo) / 5, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((v) => v >= raw)!;
  const ticks: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(Math.abs(v) < step / 1e6 ? 0 : +v.toFixed(6));
  if (!ticks.includes(0)) ticks.push(0);
  const decimals = step >= 1 ? 0 : step >= 0.1 ? 1 : 2;
  // Whole-round ticks on a 1/2/5/10 step, so they are evenly spaced (0, 5, 10, 15 ...).
  const xr = (x1 - x0) / 5, xm = 10 ** Math.floor(Math.log10(xr)), xstep = Math.max(1, [1, 2, 5, 10].map((m) => m * xm).find((v) => v >= xr)!);
  const xticks: number[] = [];
  for (let v = Math.ceil(x0 / xstep) * xstep; v <= x1; v += xstep) xticks.push(v);
  const fmt = (v: number) => `${v > 0 ? "+" : ""}${v.toFixed(decimals)}%`;
  // End-of-line labels, nudged apart so two crews at the same value never overlap.
  const ends = pts.map((p, i) => ({ i, y: sy(p[p.length - 1]?.y ?? 0), v: p[p.length - 1]?.y ?? 0 }));
  if (ends.length > 1 && Math.abs(ends[0].y - ends[1].y) < 22) { const lowerFirst = ends[0].y >= ends[1].y; ends[lowerFirst ? 0 : 1].y += 11; ends[lowerFirst ? 1 : 0].y -= 11; }
  // One glowing marker per on-chain action, pinned to that crew's snapshot for the same round.
  const marks = actions.flatMap((a) => {
    const i = crewIds.indexOf(a.crewId), snap = full[i]?.find((p) => p.x === a.round && p.x <= cap);
    return a.tx && snap ? [{ a, i, x: sx(snap.x) / W * 100, y: sy(snap.y) / H * 100 }] : [];
  // Crew B sits a hair right so same-round markers of both crews never stack exactly.
  }).map((m) => (m.i ? { ...m, x: m.x + 0.8 } : m));
  return (
    <div>
      <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Net return by round">
        <defs>
          {COLORS.map((c, i) => (<linearGradient key={i} id={`navfill${i}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={c} stopOpacity="0.4" /><stop offset="1" stopColor={c} stopOpacity="0" /></linearGradient>))}
        </defs>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={P.l} x2={W - P.r} y1={sy(t)} y2={sy(t)} stroke={t === 0 ? "#CFC4B2" : "#5E646B88"} strokeWidth={t === 0 ? 1.5 : 1} strokeDasharray={t === 0 ? "" : "3 4"} />
            <text x={P.l - 8} y={sy(t) + 5} textAnchor="end" fontSize="15" className="num" fill={t === 0 ? "#F4ECD8" : "#CFC4B2"}>{t === 0 ? "0%" : fmt(t)}</text>
          </g>
        ))}
        {xticks.map((x) => (
          <g key={x}><line x1={sx(x)} x2={sx(x)} y1={H - P.b} y2={H - P.b + 5} stroke="#CFC4B2" /><text x={sx(x)} y={H - P.b + 22} textAnchor="middle" fontSize="14" className="num" fill="#CFC4B2">{x}</text></g>
        ))}
        {pts.map((p, i) => p.length > 1 && (
          <path key={`a${i}`} d={`M${sx(p[0].x)},${sy(0)} ${p.map((q) => `L${sx(q.x)},${sy(q.y)}`).join(" ")} L${sx(p[p.length - 1].x)},${sy(0)} Z`} fill={`url(#navfill${i % 2})`} />
        ))}
        {pts.map((p, i) => (
          <polyline key={i} fill="none" stroke={COLORS[i % 2]} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" points={p.map((q) => `${sx(q.x)},${sy(q.y)}`).join(" ")} />
        ))}
        {pts.map((p, i) => series[i]?.halted && p.length > 0 && (
          <g key={`h${i}`}>
            <line x1={sx(p[p.length - 1].x)} x2={sx(p[p.length - 1].x)} y1={P.t} y2={H - P.b} stroke={COLORS[i % 2]} strokeWidth="1.5" strokeDasharray="4 4" opacity="0.7" />
            <text x={sx(p[p.length - 1].x) - 6} y={P.t + 14} textAnchor="end" fontSize="13" fontWeight="700" letterSpacing="1" fill={COLORS[i % 2]}>HALTED</text>
          </g>
        ))}
        {ends.map((e) => (
          <g key={`e${e.i}`}>
            <circle cx={sx(pts[e.i][pts[e.i].length - 1]?.x ?? x1)} cy={sy(e.v)} r="4.5" fill={COLORS[e.i % 2]} stroke="#1A1611" strokeWidth="1.5" />
            <rect x={W - P.r + 8} y={e.y - 12} width={P.r - 10} height="24" rx="3" fill={COLORS[e.i % 2]} />
            <text x={W - P.r + 8 + (P.r - 10) / 2} y={e.y + 5} textAnchor="middle" fontSize="14" fontWeight="700" className="num" fill="#15110D">{`${e.v > 0 ? "+" : ""}${e.v.toFixed(2)}%`}</text>
          </g>
        ))}
        <text x={W - 4} y={H - P.b + 22} textAnchor="end" fontSize="12" fill="#CFC4B2" letterSpacing="1">ROUND</text>
      </svg>
      {marks.map(({ a, i, x, y }) => (
        <button key={a.actionId} type="button" className={`gl-marker gl-marker--${STAGE[a.stage].tone} gl-marker--${i ? "b" : "a"}`}
          style={{ left: `${x}%`, top: `${y}%` }} onClick={() => onInspect?.(a)}
          aria-label={`${labels[i]}, round ${a.round}: ${STAGE[a.stage].label}. Open transaction`} />))}
      </div>
      {idle && <p className="mt-2 text-xs text-line">Showing rounds {x0}–{x1} of {maxRound}. Nothing moved after that.</p>}
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {labels.map((l, i) => (<span key={l + i} className="flex items-center gap-1"><i className="inline-block h-0.5 w-5" style={{ background: COLORS[i % 2] }} />{l}</span>))}
      </div>
    </div>
  );
}
