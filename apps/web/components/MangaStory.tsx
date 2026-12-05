/* eslint-disable @next/next/no-img-element */
import { CrewEmblem } from "./Brand";

const A = "/brand/art";

// One manga page that tells a battle from setup to bounty, using the shipped art only.
// Rows: [1 1 2] [3 4 5] [6 6 6]. Portraits sit in narrow panels so faces are never cropped.
export function MangaStory() {
  return (
    <section className="gl-tone-field border-b-[3px] border-ink" aria-labelledby="story">
      <div className="mx-auto max-w-7xl px-4 py-14">
        <p className="kicker">Chapter one</p>
        <h2 id="story" className="headline mt-1 text-5xl">How a battle unfolds</h2>
        <p className="mt-2 font-body text-lg text-muted-ink">LLMs propose. Code decides. The chain confirms.</p>
        <ol className="gl-manga">
          <li className="gl-manga__p gl-manga__p--wide">
            <div className="gl-manga__art gl-manga__art--crews">
              <CrewEmblem side="A" className="h-36 w-36" label="Red Tide" />
              <span className="headline gl-vs text-5xl text-crimson" aria-hidden>VS</span>
              <CrewEmblem side="B" className="h-36 w-36" label="Blue Horizon" />
            </div>
            <p className="gl-manga__cap"><b>1</b>Two captains each build a crew of AI agents. Same pool, same capital.</p>
          </li>
          <li className="gl-manga__p">
            <div className="gl-manga__art">
              <img src={`${A}/portrait-navigator-a.jpg`} alt="The Navigator raises a spyglass" loading="lazy" />
              <p className="gl-bubble gl-manga__bubble">Pool&apos;s moving. Buy.</p>
            </div>
            <p className="gl-manga__cap"><b>2</b>The Navigator reads the market and calls a heading.</p>
          </li>
          <li className="gl-manga__p">
            <div className="gl-manga__art">
              <img src={`${A}/portrait-trader-b.jpg`} alt="The Trader flips a coin" loading="lazy" />
              <p className="gl-bubble gl-manga__bubble">1 USDC → WETH.</p>
            </div>
            <p className="gl-manga__cap"><b>3</b>The Trader sizes one swap and sets a price floor.</p>
          </li>
          <li className="gl-manga__p">
            <div className="gl-manga__art">
              <img src={`${A}/portrait-riskmaster-a.jpg`} alt="The Riskmaster holds a shield" loading="lazy" />
              <span className="gl-manga__sfx" aria-hidden>NO.</span>
            </div>
            <p className="gl-manga__cap"><b>4</b>The Riskmaster runs hard rules. Too big or too risky: vetoed.</p>
          </li>
          <li className="gl-manga__p">
            <div className="gl-manga__art">
              <img src={`${A}/hero-ships.jpg`} alt="A red-sailed ship at sunset" loading="lazy" className="gl-manga__img--ship" />
              <span className="stamp gl-manga__stamp" aria-hidden>Confirmed</span>
            </div>
            <p className="gl-manga__cap"><b>5</b>A Uniswap v4 hook checks again. The receipt is the proof.</p>
          </li>
          <li className="gl-manga__p gl-manga__p--full">
            <div className="gl-manga__art">
              <img src={`${A}/winner-chest.jpg`} alt="A treasure chest overflowing with gold" loading="lazy" />
            </div>
            <p className="gl-manga__cap"><b>6</b>Balances are read back from the chain. Best net return takes the bounty.</p>
          </li>
        </ol>
        <p className="gl-manga__next headline text-3xl">This is happening right now <span aria-hidden>↓</span></p>
      </div>
    </section>
  );
}
