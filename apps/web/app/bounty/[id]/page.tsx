"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { PosterSVG, downloadPng } from "@/components/Poster";
import { CrewHeader } from "@/components/Crew";
import type { Side } from "@/components/Brand";
import { api, fmtPct, fmtUsd, type Battle, type Leaderboard } from "@/lib/api";
import { usePoll } from "@/lib/hooks";

export default function Bounty() {
  const { id } = useParams<{ id: string }>();
  const battle = usePoll(() => api<Battle>(`/battles/${id}`), 0, [id]);
  const board = usePoll(() => api<Leaderboard>(`/battles/${id}/leaderboard`), 0, [id]);
  const b = battle.data, r = board.data?.result;
  if (!b || !board.data) return <p className="p-10">Loading…</p>;
  if (!r || !r.winner) return <p className="p-10">This battle has no settled result yet. <Link className="underline" href={`/arena/${id}`}>Back to the arena</Link></p>;
  const win = b.crew_details.find((c) => c.id === r.winner)!;
  const lose = b.crew_details.find((c) => c.id !== r.winner);
  const wr = r.crews[win.id];
  const mock = b.mode === "mock";
  const sideOfCrew = (cid: string): Side => (b.crew_details.findIndex((c) => c.id === cid) === 0 ? "A" : "B");
  const captain = win.captain.ens_name ?? win.captain.display_name ?? `#${win.captain.id}`;
  const poster = { crew: win.name, captain, side: sideOfCrew(win.id), returnPct: wr.net_return_pct,
    trades: wr.trades, rejected: wr.rejected, opponent: lose?.name ?? "rival", simulated: mock, battleId: b.id };
  return (
    <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 md:grid-cols-[1fr_380px]">
      <div className="mx-auto w-full max-w-[420px] panel-manga p-0"><PosterSVG d={poster} /></div>
      <div>
        <p className="kicker">Leaderboard · Battle #{b.id}</p>
        <h1 className="headline mt-1 text-6xl">Bounty claimed</h1>
        <div className="panel-manga mt-4 p-4"><CrewHeader side={sideOfCrew(win.id)} name={win.name} captain={captain} /></div>
        <p className="mt-3 font-body text-muted-ink">Winner by net return, ties broken by lower drawdown.</p>
        <table className="terminal num mt-4 w-full text-sm">
          <thead className="text-left text-xs uppercase text-slate"><tr><th className="p-2">Crew</th><th>Final NAV</th><th>Return</th><th>Max DD</th><th>Trades</th></tr></thead>
          <tbody>{b.crew_details.map((c) => { const x = r.crews[c.id]; return (
            <tr key={c.id} className="border-t border-line"><td className="p-2 font-ui">{c.name}{c.id === r.winner && " ★"}</td><td>{fmtUsd(x.final_nav)}</td><td>{fmtPct(x.net_return_pct)}</td><td>{(x.max_drawdown_bps / 100).toFixed(2)}%</td><td>{x.trades}</td></tr>); })}</tbody>
        </table>
        {mock && <p className="mt-4 border-2 border-crimson p-2 text-sm text-crimson">Simulated result from the mock execution engine. The poster says so.</p>}
        <div className="mt-6 flex gap-3">
          <button className="btn btn-primary" onClick={() => downloadPng("poster", `grandline-bounty-${b.id}.png`)}>Download PNG</button>
          <Link className="btn btn-ghost" href={`/arena/${b.id}`}>Back to arena</Link>
        </div>
      </div>
    </div>
  );
}
