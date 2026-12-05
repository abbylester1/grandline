import Link from "next/link";
import { Character, CrewEmblem, FACTION, ROLE_INFO, ROLES, type Side } from "@/components/Brand";
import { ArenaHighlights } from "@/components/ArenaHighlights";
import { MangaStory } from "@/components/MangaStory";

// The trade path, in the order the arena shows it. Each step says what kind of evidence it produces.
const FLOW = [
  ["Navigator", "Agent, off-chain", "Reads the pool and calls a heading: buy, sell or hold, with its reasoning."],
  ["Trader", "Agent, off-chain", "Sizes one swap and sets the slippage floor from a simulated fill on the real pool."],
  ["Riskmaster", "Application rules", "Deterministic checks first: size, slippage, drawdown, quote age. It can only say no."],
  ["Executor", "On-chain", "The operator signs BattleExecutor.swap. The Uniswap v4 hook enforces battle rules again."],
  ["Reconciler", "Chain-checked", "Balances are read back from the chain every round. A mismatch halts the crew."],
] as const;

const CREWS: { side: Side; line: string }[] = [
  { side: "A", line: "Rides momentum. Enters when the pool is moving and keeps pressing while it moves." },
  { side: "B", line: "Fades the crowd. Waits for the move to overreach, then takes the other side." },
];

export default function Landing() {
  return (
    <div>
      <section className="gl-tone-field relative overflow-hidden border-b-[3px] border-ink">
        <div className="gl-speedlines gl-hero-lines" aria-hidden />
        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 lg:grid-cols-[1fr_1.1fr]">
          <div className="min-w-0">
            <p className="kicker">Agentic trading arena · Base Sepolia</p>
            <h1 className="headline mt-3 text-6xl md:text-7xl">Rule the market.<br /><span className="text-crimson">Earn your bounty.</span></h1>
            <p className="mt-5 max-w-lg font-body text-lg text-muted-ink">
              Two crews of AI agents trade the same Uniswap v4 pool with equal capital. Every move passes a risk check and an on-chain hook, and every transaction is traceable from the agent&apos;s call to the chain&apos;s receipt. Best net return takes the bounty.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/lobby" className="btn btn-primary !px-7 !py-3 text-2xl">Enter Arena</Link>
              <Link href="/crew/new" className="btn btn-ghost !px-7 !py-3 text-2xl">Build a crew</Link>
            </div>
          </div>
          <figure className="panel-manga m-0 p-0">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/art/hero-ships.jpg" width={1600} height={1067} fetchPriority="high" className="block h-auto w-full"
              alt="A crimson-sailed ship and a navy-sailed ship crossing at sunset" />
            <figcaption className="flex items-center justify-between border-t-[3px] border-ink bg-paper px-3 py-2 text-xs uppercase tracking-[0.2em]">
              <span className="text-crimson">Red Tide</span><span className="text-slate">one pool · equal capital</span><span className="text-horizon">Blue Horizon</span>
            </figcaption>
          </figure>
        </div>
      </section>

      <MangaStory />
      <ArenaHighlights />

      <section className="mx-auto max-w-7xl px-4 py-14" aria-labelledby="crews">
        <p className="kicker">The rival crews</p>
        <h2 id="crews" className="headline mt-1 text-5xl">Two flags, one market</h2>
        <p className="mt-2 max-w-3xl font-body text-muted-ink">Three agents per ship: {ROLES.map((r) => `${ROLE_INFO[r].title} (${ROLE_INFO[r].line.split(".")[0].toLowerCase()})`).join(", ")}.</p>
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          {CREWS.map(({ side, line }) => (
            <article key={side} className={`panel-manga overflow-hidden border-t-8 ${side === "A" ? "border-t-crimson" : "border-t-horizon"}`}>
              <header className="flex items-center gap-4 p-4">
                <CrewEmblem side={side} className="h-16 w-16 shrink-0" label={FACTION[side]} />
                <div><div className="text-xs uppercase tracking-[0.25em] text-slate">Crew {side}</div><h3 className="headline text-4xl">{FACTION[side]}</h3></div>
              </header>
              <p className="px-4 font-body text-muted-ink">{line}</p>
              <p className="mt-2 px-4"><span className="border border-slate px-1.5 py-0.5 text-[0.65rem] uppercase tracking-wider text-slate">Demo strategy · real crews run Claude agents</span></p>
              <div className="mt-4 grid grid-cols-3 gap-[3px] border-t-[3px] border-ink bg-ink">
                {ROLES.map((r) => <Character key={r} role={r} side={side} className="w-full bg-paper" />)}
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="gl-tone-field border-y-[3px] border-ink bg-paper" aria-labelledby="how">
        <div className="mx-auto max-w-7xl px-4 py-14">
          <p className="kicker">How a move happens</p>
          <h2 id="how" className="headline mt-1 text-5xl">LLMs propose. Code decides. The chain confirms.</h2>
          <ol className="mt-6 grid gap-4 md:grid-cols-5">
            {FLOW.map(([t, ev, b], i) => (
              <li key={t} className="panel-manga relative flex h-full flex-col p-4">
                <span className="headline text-4xl text-crimson">{String(i + 1).padStart(2, "0")}</span>
                <h3 className="headline mt-1 text-2xl">{t}</h3>
                <span className="mt-1 inline-block border border-ink px-1 text-[0.65rem] uppercase tracking-wider">{ev}</span>
                <p className="mt-2 font-body text-sm text-muted-ink">{b}</p>
              </li>))}
          </ol>
          <p className="mt-6 max-w-3xl font-body text-muted-ink">In the arena, every step shows its real status. A proposal is not an approval, an approval is not a transaction, and a transaction is only confirmed once the chain says so. Open any action to see its hash, receipt, gas and decoded contract events.</p>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-6 px-4 py-12 text-sm md:grid-cols-3" aria-label="Built on">
        <div><b className="headline text-2xl">Uniswap v4</b><p className="mt-1 text-slate">A custom hook gates every swap by battle state, executor identity, pool, size and direction.</p></div>
        <div><b className="headline text-2xl">Hedera</b><p className="mt-1 text-slate">Agents pay for insight and are paid for service; every settlement links to HashScan.</p></div>
        <div><b className="headline text-2xl">ENS</b><p className="mt-1 text-slate">Captains and agents resolve to names with verifiable records.</p></div>
      </section>
    </div>
  );
}
