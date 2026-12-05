/* eslint-disable @next/next/no-img-element */
// Official partner marks, unmodified, from each project's own brand source (see docs/v2/ASSET-MANIFEST.md).
// Shown only to say what GRANDLINE is built on; no endorsement or partnership is implied.
const P = "/brand/partners";

export const PARTNERS = [
  { name: "Uniswap v4", href: "https://uniswap.org", logo: "uniswap", w: 1001, h: 251, wordmark: true,
    line: "A custom hook enforces every battle rule on-chain: who trades, which pool, how big, which way." },
  { name: "Hedera", href: "https://hedera.com", logo: "hedera", w: 1200, h: 1200, wordmark: false,
    line: "Agents pay and get paid for work. Every payment settles on HashScan." },
  { name: "ENS", href: "https://ens.domains", logo: "ens", w: 300, h: 94, wordmark: true,
    line: "Captains and agents carry names anyone can verify." },
] as const;

function Mark({ p, dark }: { p: (typeof PARTNERS)[number]; dark?: boolean }) {
  return (
    <span className="gl-partner__mark">
      <img src={`${P}/${p.logo}${dark ? "-white" : ""}.svg`} width={p.w} height={p.h} alt={p.wordmark ? p.name : ""}
        className={p.wordmark ? "h-7 w-auto" : "h-8 w-8"} />
      {!p.wordmark && <span className="headline text-2xl">{p.name}</span>}
    </span>
  );
}

export function BuiltOn() {
  return (
    <section className="mx-auto max-w-7xl px-4 py-12" aria-labelledby="built-on">
      <p className="kicker">Built on</p>
      <h2 id="built-on" className="sr-only">Built on</h2>
      <ul className="mt-4 grid gap-6 md:grid-cols-3">
        {PARTNERS.map((p) => (
          <li key={p.name} className="gl-partner">
            <a href={p.href} target="_blank" rel="noreferrer" aria-label={`${p.name} (opens in new tab)`}><Mark p={p} /></a>
            <p className="mt-2 font-body text-sm text-muted-ink">{p.line}</p>
          </li>))}
      </ul>
    </section>
  );
}

export function PartnerMarks() {
  return (
    <ul className="flex flex-wrap items-center gap-6" aria-label="Built on">
      {PARTNERS.map((p) => (
        <li key={p.name}><a href={p.href} target="_blank" rel="noreferrer" aria-label={`${p.name} (opens in new tab)`} className="opacity-80 hover:opacity-100"><Mark p={p} dark /></a></li>))}
    </ul>
  );
}
