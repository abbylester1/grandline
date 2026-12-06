// One place for user-facing wording: what the API said, in plain words, with the next step.
// The API's own `detail` strings are for developers; map the ones a user can hit.

const MAP: [RegExp, string][] = [
  [/trading window has not elapsed|cannot end from/i, "Too early to end. The trading window is still open. End becomes available when the timer reaches zero."],
  [/trading window has closed/i, "Trading has closed, so no more rounds can run. End the battle, then settle it."],
  [/cannot settle from ACTIVE/i, "End the battle first, then settle it."],
  [/cannot settle from COMPLETED|cannot end from COMPLETED/i, "This battle is already settled."],
  [/cannot trade in status/i, "Rounds can only run while the battle is live."],
  [/only the (battle )?creator/i, "Only the person who created this battle can do that."],
  [/missing bearer token|invalid token|401/i, "Your session expired. Log in again."],
  [/wallet already linked to another account/i, "That wallet is already linked to another captain."],
  [/no wallet linked/i, "Connect a wallet first, then link your ENS name."],
  [/does not resolve|resolve/i, "That ENS name does not point to your wallet. Use a name your connected wallet owns."],
  [/ENS reader not configured/i, "ENS lookups are temporarily unavailable. Try again later."],
  [/Failed to fetch|NetworkError|load failed/i, "Can't reach the GRANDLINE API. Check your connection and try again."],
];

/** Plain-words version of an API error. Unknown errors pass through unchanged so nothing is hidden. */
export function friendly(err: unknown): string {
  const raw = err instanceof Error ? err.message : String(err);
  return MAP.find(([re]) => re.test(raw))?.[1] ?? raw;
}

/** 8 -> "8 s", 90 -> "1.5 min", 600 -> "10 min". */
export const fmtDur = (s: number) => (s < 60 ? `${s} s` : `${Math.round((s / 60) * 10) / 10} min`);

export const COPY = {
  halted: (name: string) => `${name} stopped trading: its books did not match the chain. This is the safety check working. At the end it is scored from its on-chain balances.`,
  bountyRule: "Bounty = the winner's net return % x 1000, never below zero. A flat result earns no bounty.",
  noTrades: "No trades. It held every round.",
  scoreNote: "Scores use the pool's own price. On a thin testnet pool, big buys move it, so a large gain is not proof of skill.",
  walletCreating: "Creating your wallet…",
  walletMissing: "No wallet yet. Connect the one you already use.",
} as const;
