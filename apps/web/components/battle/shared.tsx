"use client";
// Shared bits of the battle view. Rules (spec): proposal ≠ approval ≠ submission ≠ confirmation;
// reverted is never shown as a success; nothing missing is filled in.
import { useState } from "react";
import { STAGE, type Stage } from "@/lib/battle";

const TONE: Record<string, string> = { neutral: "gl-tone-neutral", pending: "gl-tone-pending", good: "gl-tone-good", bad: "gl-tone-bad" };

export function StatusBadge({ stage }: { stage: Stage }) {
  const s = STAGE[stage];
  return <span className={`gl-badge ${TONE[s.tone]}`} data-stage={stage}>{s.label}</span>;
}

/** Raw token units -> human, using the decimals the API reports for the token. */
export function fmtRaw(v: string | undefined, decimals: number, dp = 6) {
  if (v == null) return "Not available";
  const n = BigInt(v), neg = n < 0n, a = neg ? -n : n, base = 10n ** BigInt(decimals);
  const frac = (a % base).toString().padStart(decimals, "0").slice(0, dp).replace(/0+$/, "");
  return `${neg ? "-" : ""}${(a / base).toLocaleString("en-US")}${frac ? "." + frac : ""}`;
}

export function Copy({ text }: { text: string }) {
  const [ok, setOk] = useState(false);
  return <button type="button" className="gl-copy" aria-label="Copy to clipboard"
    onClick={() => { void navigator.clipboard?.writeText(text); setOk(true); setTimeout(() => setOk(false), 1200); }}>{ok ? "Copied" : "Copy"}</button>;
}
