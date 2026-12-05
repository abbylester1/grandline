import Link from "next/link";
import { Logo } from "./Brand";
import { PartnerMarks } from "./Partners";

export function Footer() {
  return (
    <footer className="mt-16 bg-ink text-parchment">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-6 px-4 py-8">
        <Logo variant="dark" className="gl-logo--lg" />
        <PartnerMarks />
        <p className="w-full font-body text-sm text-line">Testnet. Scores come from the chain, not the agents. <Link className="underline" href="/about">About GRANDLINE</Link></p>
      </div>
    </footer>
  );
}
