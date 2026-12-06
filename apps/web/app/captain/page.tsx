"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { CrewEmblem, Emblem, sideOf } from "@/components/Brand";
import { api, fmtPct, short, type BattleSummary, type Leaderboard, type Me } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";
import { LoginGate } from "@/components/States";
import { COPY, friendly } from "@/lib/messages";

type Profile = { record: { battles: number; wins: number; best_net_return_pct: number | null } };
type HistoryRow = { battle: BattleSummary; crewName: string; won: boolean; ret: number | null };

/** One clear next move, from what the captain has and where their battles are. */
function NextStep({ crews, history }: { crews: number; history: HistoryRow[] }) {
  const open = history.find((h) => h.battle.status !== "COMPLETED");
  const [label, text, href] = crews === 0 ? ["Build your first crew", "You need a crew before you can battle.", "/crew/new"]
    : !open ? ["Join or create a battle", history.length ? "Your battles are finished. Start another." : "Your crew is ready. Pick a battle in the lobby or create one.", "/lobby"]
    : open.battle.status === "CREATED" ? ["Open your battle", open.battle.crew_details.length < 2 ? `Battle #${open.battle.id} is waiting for an opponent.` : `Battle #${open.battle.id} is waiting to start.`, `/arena/${open.battle.id}`]
    : open.battle.status === "ACTIVE" ? ["Watch it live", `Battle #${open.battle.id} is running.`, `/arena/${open.battle.id}`]
    : ["Open your battle", `Battle #${open.battle.id} is ${open.battle.status.toLowerCase().replace("_", " ")}.`, `/arena/${open.battle.id}`];
  return <div className="panel mt-4 flex flex-wrap items-center gap-3 p-3"><span className="kicker">Next step</span><span className="text-sm">{text}</span><Link className="btn btn-primary !py-1 text-sm" href={href}>{label}</Link></div>;
}

const stateText = (b: BattleSummary) =>
  b.status === "CREATED" ? (b.crew_details.length < 2 ? "Waiting for opponent" : "Created")
  : b.status === "CREWS_REGISTERED" ? "Ready to start" : b.status === "ACTIVE" ? "Live" : b.status === "SETTLING" ? "Settling" : "Complete";

/** Bounty for one win, same rule as the poster: net return % x 1000, never negative. */
const bountyOf = (ret: number | null) => Math.max(0, Math.round((ret ?? 0) * 1000));

export default function CaptainPage() {
  const auth = useAuth();
  const me = usePoll(async () => (auth.authenticated ? api<Me>("/me", { headers: await auth.headers() }) : null), 0, [auth.authenticated, auth.identityKey]);
  const prof = usePoll(async () => (me.data ? api<Profile>(`/captains/${me.data.id}`) : null), 0, [me.data?.id]);
  const history = usePoll(async (): Promise<HistoryRow[]> => {
    const mine = new Set(me.data?.crews.map((c) => c.id) ?? []);
    if (!mine.size) return [];
    const battles = (await api<BattleSummary[]>("/battles")).filter((b) => b.crew_details.some((c) => mine.has(c.id)));
    return Promise.all(battles.map(async (b) => {
      const crew = b.crew_details.find((c) => mine.has(c.id))!;
      const lb = b.status === "COMPLETED" ? await api<Leaderboard>(`/battles/${b.id}/leaderboard`).catch(() => null) : null;
      return { battle: b, crewName: crew.name, won: b.winner === crew.id, ret: lb?.result?.crews[crew.id]?.net_return_pct ?? null };
    }));
  }, 0, [me.data?.crews.map((c) => c.id).join(",")]);
  // After a wallet connects, Privy needs a moment to put it in the identity token the API reads.
  useEffect(() => {
    if (!auth.wallet) return;
    const t = setTimeout(() => void me.refresh(), 1500);
    return () => clearTimeout(t);
  }, [auth.wallet]);
  const [ens, setEns] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  async function link() {
    setMsg(null);
    try { await api("/captains/me/ens", { headers: await auth.headers(), body: { name: ens } }); setMsg("ENS name linked."); await me.refresh(); }
    catch (e) { setMsg(friendly(e)); }
  }
  if (!auth.authenticated) return <LoginGate kicker="Captain" title="Your captain profile"><p className="mt-2 font-body text-muted-ink">Log in to see your crews, record and bounty.</p></LoginGate>;
  const m = me.data;
  const H = history.data ?? [];
  const bounty = H.filter((h) => h.won).reduce((s, h) => s + bountyOf(h.ret), 0);
  const firstCrew = m?.crews[0];
  const pending = H.filter((h) => h.battle.status !== "COMPLETED").length;

  return (
    <div className="mx-auto max-w-7xl px-4 py-10">
      <div className="grid gap-8 md:grid-cols-[260px_1fr]">
        {/* Captain portrait: the captain's crew emblem (the brand kit has no captain portraits yet). */}
        <div className="panel-manga screentone p-6">
          {firstCrew ? <CrewEmblem side={sideOf(firstCrew.emblem)} className="w-full" label={firstCrew.name} /> : <Emblem className="w-full" />}
        </div>
        <div>
          <p className="kicker">Captain</p>
          <h1 className="headline mt-1 break-words text-6xl">{m?.ens_name ?? m?.display_name ?? (firstCrew ? `Captain of ${firstCrew.name}` : m ? `Captain #${m.id}` : "Captain")}</h1>
          <dl className="mt-2 grid gap-1 text-sm">
            <div className="flex gap-2"><dt className="w-16 text-slate">ENS</dt><dd className="num">{m?.ens_name ?? "not linked"}</dd></div>
            <div className="flex gap-2"><dt className="w-16 text-slate">Wallet</dt><dd className="num" title={m?.wallet_address ?? undefined}>{short(m?.wallet_address)}</dd></div>
            <div className="flex gap-2"><dt className="w-16 text-slate">Crew</dt><dd>{m?.crews.map((c) => c.name).join(", ") || "none"}</dd></div>
          </dl>
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {([["Completed battles", prof.data?.record.battles], ["Wins", prof.data?.record.wins],
              ["Best return", prof.data?.record.best_net_return_pct == null ? "-" : fmtPct(prof.data.record.best_net_return_pct)],
              ["Bounty", bounty.toLocaleString("en-US")]] as const).map(([l, v]) => (
              <div key={l} className="terminal p-3" title={l === "Bounty" ? COPY.bountyRule : undefined}><div className="num text-2xl">{v ?? "-"}</div><div className="text-xs uppercase tracking-wider text-slate">{l}</div></div>
            ))}
          </div>
          <NextStep crews={m?.crews.length ?? 0} history={H} />
          {pending > 0 && <p className="mt-2 text-xs text-slate">Stats count finished battles only. {pending} of your battle{pending > 1 ? "s are" : " is"} not finished yet.</p>}
        </div>
      </div>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1fr_340px]">
        <section aria-labelledby="hist">
          <h2 id="hist" className="headline text-4xl">Battle history</h2>
          {H.length === 0 ? <p className="mt-2 text-slate">No battles yet. <Link className="underline" href="/lobby">Enter the arena</Link>.</p> : (
            <table className="terminal num mt-3 w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate"><tr><th className="p-2">Battle</th><th>Crew</th><th>Status</th><th>Return</th><th className="pr-2 text-right">Result</th></tr></thead>
              <tbody>{H.map((h) => (
                <tr key={h.battle.id} className="border-t border-line">
                  <td className="p-2"><Link className="inline-block min-h-6 min-w-6 px-1 py-1 underline" href={h.battle.status === "COMPLETED" ? `/bounty/${h.battle.id}` : `/arena/${h.battle.id}`}>#{h.battle.id}</Link></td>
                  <td className="font-ui">{h.crewName}</td><td>{stateText(h.battle)}</td><td>{fmtPct(h.ret)}</td>
                  <td className="pr-2 text-right">{h.battle.status !== "COMPLETED" ? "-" : h.won ? <span className="text-crimson">WON · {bountyOf(h.ret).toLocaleString("en-US")}</span> : "lost"}</td>
                </tr>))}</tbody>
            </table>
          )}
          {m?.crews.length === 0 && <p className="mt-3 text-slate">No crew yet. <Link className="underline" href="/crew/new">Build one</Link>.</p>}
        </section>
        <section aria-labelledby="ens" className="panel h-fit p-5">
          <h2 id="ens" className="headline text-3xl">ENS identity <span className="text-sm text-slate">(optional)</span></h2>
          <p className="mt-1 text-sm text-slate">Your crew already has its own ENS names. This is only your public captain name: instead of "Captain" you show as <span className="num">you.eth</span>. Skipping it changes nothing about your battles.</p>
          <ol className="mt-3 grid gap-3 text-sm">
            <li>
              <b>1. Wallet</b>{" "}
              {m?.wallet_address ? <span className="num text-slate" title={m.wallet_address}>connected: {short(m.wallet_address)}</span>
                : auth.wallet ? <span className="text-slate">{COPY.walletCreating}</span> : <span className="text-slate">{COPY.walletMissing}</span>}
              {!m?.wallet_address && (auth.linkWallet
                ? <div><button className="btn btn-primary mt-2" onClick={auth.linkWallet}>Connect wallet</button></div>
                : <p className="mt-1 text-slate">Wallet linking is available with a real login.</p>)}
              {auth.linkResult && !m?.wallet_address && <p className="mt-1" role="status">{auth.linkResult.message}</p>}
            </li>
            <li className={m?.wallet_address ? "" : "opacity-50"}>
              <b>2. Name and link</b>
              <p className="text-slate">The name must point to the wallet above, on Sepolia. We check it live, so a name you don&apos;t own is refused.</p>
              <div className="mt-2 flex gap-2">
                <label className="sr-only" htmlFor="ens-name">ENS name</label>
                <input id="ens-name" className="field num" placeholder="name.eth" value={ens} disabled={!m?.wallet_address} onChange={(e) => setEns(e.target.value)} />
                <button className="btn btn-primary" onClick={link} disabled={!ens || !m?.wallet_address}>Link</button>
              </div>
            </li>
          </ol>
          {msg && <p className="mt-2 text-sm" role="status">{msg}</p>}
        </section>
      </div>
    </div>
  );
}
