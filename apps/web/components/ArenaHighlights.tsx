"use client";
import Link from "next/link";
import { api, fmtPct, fmtUnits, fmtUsd, short, type BattleSummary, type CrewDetail, type Leaderboard, type TxList } from "@/lib/api";
import { usePoll } from "@/lib/hooks";
import { CrewEmblem, sideOf } from "./Brand";

/** Landing: featured battle (live first, else most recent) and top crews by wins. */
export function ArenaHighlights() {
  const list = usePoll(() => api<BattleSummary[]>("/battles"), 10_000);
  const battles = list.data ?? [];
  const featured = battles.find((b) => b.status === "ACTIVE") ?? battles.find((b) => b.crew_details.length === 2) ?? battles[0];

  const wins = new Map<string, { crew: CrewDetail; wins: number }>();
  for (const b of battles) {
    const w = b.winner && b.crew_details.find((c) => c.id === b.winner);
    if (w) wins.set(w.id, { crew: w, wins: (wins.get(w.id)?.wins ?? 0) + 1 });
  }
  const fid = featured?.id;
  const board = usePoll(async () => (fid ? api<Leaderboard>(`/battles/${fid}/leaderboard`) : null), 15_000, [fid]);
  const txs = usePoll(async () => (fid ? api<TxList>(`/battles/${fid}/transactions`) : null), 15_000, [fid]);
  const lastTx = txs.data?.transactions.filter((t) => t.state === "confirmed").at(-1);
  const navOf = (cid?: string) => board.data?.ranking.find((r) => r.crew_id === cid);
  const top = [...wins.values()].sort((a, z) => z.wins - a.wins).slice(0, 3);

  return (
    <section className="mx-auto grid max-w-7xl gap-6 px-4 pt-14 lg:grid-cols-[1.4fr_1fr]">
      <div className="panel-manga min-w-0 p-5">
        <p className="kicker">Featured battle</p>
        {list.error && <p className="mt-3 text-sm text-slate">The arena is offline right now.</p>}
        {!list.error && !featured && <p className="mt-3 font-body text-muted-ink">No battles yet. <Link className="underline" href="/lobby">Open the first one.</Link></p>}
        {featured && (
          <div className="mt-3">
            <div className="flex items-center justify-between gap-4">
              {[0, 1].map((i) => {
                const c = featured.crew_details[i];
                return (
                  <div key={i} className={`flex min-w-0 flex-1 items-center gap-3 ${i ? "flex-row-reverse text-right" : ""}`}>
                    <CrewEmblem side={i ? "B" : "A"} className="h-12 w-12 shrink-0 sm:h-16 sm:w-16" label={c?.name} />
                    <span className="min-w-0"><span className="headline block truncate text-2xl sm:text-3xl">{c?.name ?? "Open seat"}</span>
                      {navOf(c?.id)?.nav != null && <span className="num block text-sm text-slate">{fmtUsd(navOf(c?.id)!.nav)} · {fmtPct(navOf(c?.id)!.net_return_pct)}</span>}</span>
                  </div>
                );
              })}
            </div>
            <p className="relative mt-2 overflow-hidden py-1 text-center" aria-hidden><span className="gl-speedlines" /><span className="headline gl-vs relative text-5xl text-crimson">VS</span></p>
            <div className="num mt-2 flex flex-wrap items-center justify-center gap-3 text-sm text-slate">
              <span className="border border-ink px-2 text-ink">{featured.status}</span>
              <span>{fmtUnits(featured.starting_capital, 0)} USDC each</span>
              <span>{Math.round(featured.duration_seconds / 60)} min</span>
            </div>
            {lastTx?.tx_hash && txs.data && (
              <p className="num mt-3 text-center text-xs text-slate">Latest confirmed swap: round {lastTx.round} ·{" "}
                <a className="underline" href={`${txs.data.explorer_tx}${lastTx.tx_hash}`} target="_blank" rel="noreferrer">{short(lastTx.tx_hash, 4)}</a> · block {lastTx.block_number}</p>)}
            <div className="mt-4 text-center">
              <Link className="btn btn-primary" href={featured.status === "COMPLETED" ? `/bounty/${featured.id}` : `/arena/${featured.id}`}>
                {featured.status === "COMPLETED" ? "See the bounty" : "Watch battle"} #{featured.id}
              </Link>
            </div>
          </div>
        )}
      </div>
      <div className="panel-manga min-w-0 p-5">
        <p className="kicker">Top crews</p>
        {top.length === 0 ? (
          <div className="mt-3 flex items-center gap-4">
            <div className="flex h-28 w-20 shrink-0 flex-col items-center justify-center border-2 border-dashed border-ink bg-parchment text-center" aria-hidden>
              <span className="headline text-lg">Wanted</span><span className="headline text-3xl text-crimson">?</span>
            </div>
            <div className="font-body">
              <p>No bounty claimed yet. The first crew to win a settled battle gets the first poster.</p>
              <a href="/crew/new" className="gl-link mt-2 inline-block">Build a crew</a>
            </div>
          </div>) : (
          <ol className="mt-3 space-y-3">
            {top.map(({ crew, wins: n }, i) => (
              <li key={crew.id} className="flex items-center gap-3 border-b border-line pb-2">
                <span className="headline w-6 text-2xl text-crimson">{i + 1}</span>
                <CrewEmblem side={sideOf(crew.emblem)} className="h-10 w-10" label={crew.name} />
                <span className="min-w-0 flex-1 truncate font-body">{crew.name}</span>
                <span className="num text-sm">{n} {n === 1 ? "win" : "wins"}</span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
