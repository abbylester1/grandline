import { Logo } from "./Brand";

export function Footer() {
  return (
    <footer className="mt-16 bg-ink text-parchment">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-6 px-4 py-8">
        <Logo variant="dark" className="w-64" />
        <p className="font-body text-sm text-line">Testnet only. Results come from on-chain balances, never from what an agent says.</p>
      </div>
    </footer>
  );
}
