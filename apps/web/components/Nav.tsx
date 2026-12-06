"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Logo } from "./Brand";
import { setSound, useSound } from "@/lib/sfx";

const LINKS = [["/lobby", "Arena"], ["/crew/new", "New crew"], ["/captain", "Captain"], ["/about", "About"]] as const;

export function Nav() {
  const auth = useAuth();
  const path = usePathname();
  const sound = useSound();
  return (
    <header className="border-b-[3px] border-ink bg-paper">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2">
        <Link href="/" aria-label="GRANDLINE home"><Logo /></Link>
        <nav aria-label="Main" className="order-3 flex w-full gap-4 overflow-x-auto whitespace-nowrap font-display text-base tracking-wider sm:order-none sm:w-auto sm:text-lg">
          {LINKS.map(([href, label]) => (
            <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}
              className={`border-b-2 ${path.startsWith(href) ? "border-crimson text-crimson" : "border-transparent hover:text-crimson"}`}>{label}</Link>
          ))}
        </nav>
        <div className="ml-auto flex flex-nowrap items-center gap-2 text-sm sm:gap-3">
          <button type="button" className="btn btn-ghost hidden !px-2 sm:inline-flex !py-1 text-sm" aria-pressed={sound} onClick={() => setSound(!sound)}
            aria-label="Battle sound effects" title={sound ? "Sound on" : "Sound off"}>{sound ? "🔊" : "🔇"}</button>
          {auth.mode === "dev" && <span className="border border-crimson px-1.5 py-0.5 text-[0.65rem] uppercase tracking-wider text-crimson" title="Demo sign-in: no wallet">demo</span>}
          {!auth.ready ? null : auth.authenticated ? (
            <>
              <span className="num hidden text-slate sm:inline">{auth.label}</span>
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
