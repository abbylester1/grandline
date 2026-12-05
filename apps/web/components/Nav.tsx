"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";

export function Nav() {
  const auth = useAuth();
  return (
    <header className="border-b-2 border-ink bg-paper">
      <div className="mx-auto flex max-w-7xl items-center gap-6 px-4 py-3">
        <Link href="/" className="font-display text-2xl tracking-widest text-ink">GRAND<span className="text-crimson">LINE</span></Link>
        <nav className="flex gap-4 text-sm uppercase tracking-wider">
          <Link href="/lobby" className="hover:text-crimson">Lobby</Link>
          <Link href="/crew/new" className="hover:text-crimson">New crew</Link>
          <Link href="/captain" className="hover:text-crimson">Captain</Link>
        </nav>
        <div className="ml-auto flex items-center gap-3 text-sm">
          {auth.mode === "dev" && <span className="border border-crimson px-2 py-0.5 text-xs uppercase text-crimson">demo auth</span>}
          {!auth.ready ? null : auth.authenticated ? (
            <>
              <span className="num text-slate">{auth.label}</span>
              <button className="btn btn-ghost !py-1 text-sm" onClick={auth.logout}>Log out</button>
            </>
          ) : (
            <button className="btn btn-primary !py-1 text-sm" onClick={() => auth.login()}>Log in</button>
          )}
        </div>
      </div>
    </header>
  );
}
