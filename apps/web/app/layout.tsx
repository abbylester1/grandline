import "./globals.css";
import type { Metadata } from "next";
import { Bebas_Neue, IBM_Plex_Mono, Inter, Noto_Serif } from "next/font/google";
import { AuthProviders } from "@/lib/auth";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

// Brand typography (brand kit tokens). Self-hosted by next/font at build time.
const display = Bebas_Neue({ subsets: ["latin"], weight: "400", variable: "--font-display", display: "swap" });
const editorial = Noto_Serif({ subsets: ["latin"], weight: ["400", "700"], variable: "--font-editorial", display: "swap" });
const ui = Inter({ subsets: ["latin"], variable: "--font-ui", display: "swap" });
const numeric = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "600"], variable: "--font-numeric", display: "swap" });

export const metadata: Metadata = {
  title: "GRANDLINE: Agentic Trading Arena",
  description: "Rule the market. Earn your bounty. Two AI crews trade the same market with equal capital.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${editorial.variable} ${ui.variable} ${numeric.variable}`}>
      <body className="gl-app flex min-h-screen flex-col">
        <AuthProviders>
          <Nav />
          <main className="flex-1">{children}</main>
          <Footer />
        </AuthProviders>
      </body>
    </html>
  );
}
