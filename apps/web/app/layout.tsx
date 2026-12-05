import "./globals.css";
import type { Metadata } from "next";
import { AuthProviders } from "@/lib/auth";
import { Nav } from "@/components/Nav";

export const metadata: Metadata = { title: "GRANDLINE: autonomous AI trading arena", description: "Two AI crews. One pool. Every trade on-chain." };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <AuthProviders>
          <Nav />
          <main>{children}</main>
        </AuthProviders>
      </body>
    </html>
  );
}
