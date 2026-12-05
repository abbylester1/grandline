/* eslint-disable @next/next/no-img-element */
import { CrewEmblem } from "./Brand";

const A = "/brand/art";

// One manga page that tells a battle from setup to bounty, using the shipped art only.
export function MangaStory() {
  return (
    <section className="gl-tone-field border-b-[3px] border-ink" aria-labelledby="story">
      <div className="mx-auto max-w-7xl px-4 py-14">
        <p className="kicker">Chapter one</p>
        <h2 id="story" className="headline mt-1 text-5xl">How a battle unfolds</h2>
        <ol className="gl-manga">
          <li className="gl-manga__p gl-manga__p--wide gl-manga__p--crews">
            <div className="flex items-center justify-center gap-6">
              <CrewEmblem side="A" className="h-24 w-24" label="Red Tide" />
              <span className="headline gl-vs text-5xl text-crimson" aria-hidden>VS</span>
              <CrewEmblem side="B" className="h-24 w-24" label="Blue Horizon" />
            </div>
            <p className="gl-manga__cap"><b>1.</b> Two captains each build a crew of AI agents. Same pool, same capital.</p>
          </li>
          <li className="gl-manga__p">
            <img src={`${A}/portrait-navigator-a.jpg`} alt="The Navigator raises a spyglass" loading="lazy" />
            <p className="gl-bubble gl-manga__bubble">The pool is moving. Heading: buy.</p>
            <p className="gl-manga__cap"><b>2.</b> The Navigator reads the market and calls a heading.</p>
          </li>
          <li className="gl-manga__p">
            <img src={`${A}/portrait-trader-b.jpg`} alt="The Trader flips a coin" loading="lazy" />
            <p className="gl-bubble gl-manga__bubble">1 USDC for WETH. Floor set from a simulated fill.</p>
            <p className="gl-manga__cap"><b>3.</b> The Trader sizes one precise swap.</p>
          </li>
          <li className="gl-manga__p gl-manga__p--wide">
            <img src={`${A}/portrait-riskmaster-a.jpg`} alt="The Riskmaster blocks with a shield" loading="lazy" />
            <span className="gl-manga__sfx" aria-hidden>NO.</span>
            <p className="gl-manga__cap"><b>4.</b> The Riskmaster runs hard rules. Too big, too slippy, too stale: vetoed. Code decides, not the model.</p>
          </li>
          <li className="gl-manga__p gl-manga__p--wide">
            <img src={`${A}/hero-ships.jpg`} alt="Ships under sail at sunset" loading="lazy" />
            <span className="stamp gl-manga__stamp" aria-hidden>Confirmed</span>
            <p className="gl-manga__cap"><b>5.</b> Approved swaps go on-chain. A Uniswap v4 hook checks the rules again, and the chain&apos;s receipt is the only proof that counts.</p>
          </li>
          <li className="gl-manga__p">
            <img src={`${A}/winner-chest.jpg`} alt="A treasure chest overflowing with gold" loading="lazy" />
            <p className="gl-manga__cap"><b>6.</b> Balances are read back from the chain. Best net return takes the bounty.</p>
          </li>
        </ol>
        <p className="gl-manga__next headline text-3xl">This is happening right now <span aria-hidden>↓</span></p>
      </div>
    </section>
  );
}
