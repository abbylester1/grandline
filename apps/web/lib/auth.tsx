"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { PrivyProvider, useIdentityToken, usePrivy } from "@privy-io/react-auth";

// One interface for both providers so pages never care which login is active.
export type Auth = {
  ready: boolean; authenticated: boolean; label: string | null; mode: "privy" | "dev";
  /** Privy only: opens the connect-wallet flow. `wallet` is the connected address, if any. */
  linkWallet?: () => void; wallet?: string | null;
  login: (devName?: string) => void; logout: () => void; headers: () => Promise<Record<string, string>>;
};
const Ctx = createContext<Auth | null>(null);
export const useAuth = () => { const c = useContext(Ctx); if (!c) throw new Error("AuthProvider missing"); return c; };

/** LOCAL DEMO ONLY: matches the API's dev verifier (GRANDLINE_DEV_AUTH=1). Never use against a public API. */
function DevAuth({ children }: { children: React.ReactNode }) {
  const [name, setName] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => { setName(localStorage.getItem("grandline.dev.name")); setReady(true); }, []);
  const login = useCallback((n?: string) => {
    const v = (n ?? window.prompt("Demo captain name (letters, e.g. alice or bob)") ?? "").trim().toLowerCase().replace(/[^a-z0-9]/g, "");
    if (v) { localStorage.setItem("grandline.dev.name", v); setName(v); }
  }, []);
  const logout = useCallback(() => { localStorage.removeItem("grandline.dev.name"); setName(null); }, []);
  const value = useMemo<Auth>(() => ({
    ready, authenticated: !!name, label: name, mode: "dev", login, logout,
    headers: async (): Promise<Record<string, string>> => (name ? { Authorization: `Bearer dev:${name}` } : {}),
  }), [ready, name, login, logout]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

/** Privy: sends the access token as Bearer and the identity token in Privy's `privy-id-token` header (docs.privy.io). */
function PrivyBridge({ children }: { children: React.ReactNode }) {
  const { ready, authenticated, login, logout, getAccessToken, user, linkWallet } = usePrivy();
  const { identityToken } = useIdentityToken();
  const value = useMemo<Auth>(() => ({
    ready, authenticated, mode: "privy",
    label: user?.email?.address ?? user?.wallet?.address ?? (authenticated ? "captain" : null),
    login: () => login(), logout: () => { void logout(); },
    linkWallet: () => linkWallet(), wallet: user?.wallet?.address ?? null,
    headers: async () => {
      const t = await getAccessToken();
      return t ? { Authorization: `Bearer ${t}`, ...(identityToken ? { "privy-id-token": identityToken } : {}) } : {};
    },
  }), [ready, authenticated, user, identityToken, login, logout, getAccessToken, linkWallet]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function AuthProviders({ children }: { children: React.ReactNode }) {
  const appId = process.env.NEXT_PUBLIC_PRIVY_APP_ID;
  if (!appId) return <DevAuth>{children}</DevAuth>;
  return <PrivyProvider appId={appId} config={{
    appearance: {
      theme: "#FDFBF6", accentColor: "#A92B2B", showWalletLoginFirst: true,
      logo: "https://grandline1-one.vercel.app/brand/logo/grandline-primary.png",
      landingHeader: "Join the GRANDLINE crew",
      loginMessage: "Testnet only. No real funds.",
    },
    loginMethods: ["wallet", "email"], // existing wallet, or email
    embeddedWallets: { ethereum: { createOnLogin: "users-without-wallets" } }, // email users get a wallet automatically
  }}><PrivyBridge>{children}</PrivyBridge></PrivyProvider>;
}
