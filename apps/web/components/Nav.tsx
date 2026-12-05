"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Logo } from "./Brand";

const LINKS = [["/lobby", "Arena"], ["/crew/new", "New crew"], ["/captain", "Captain"]] as const;

export function Nav() {
  const auth = useAuth();
  const path = usePathname();
  return (
    <header className="border-b-[3px] border-ink bg-paper">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2">
        <Link href="/" aria-label="GRANDLINE home"><Logo className="w-44 sm:w-52" /></Link>
        <nav aria-label="Main" className="flex gap-5 font-display text-lg tracking-wider">
          {LINKS.map(([href, label]) => (
            <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}
              className={`border-b-2 ${path.startsWith(href) ? "border-crimson text-crimson" : "border-transparent hover:text-crimson"}`}>{label}</Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-3 text-sm">
          {auth.mode === "dev" && <span className="border border-crimson px-2 py-0.5 text-xs uppercase tracking-wider text-crimson">demo auth</span>}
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
