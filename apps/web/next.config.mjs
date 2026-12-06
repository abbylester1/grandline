/** @type {import('next').NextConfig} */
// DEV_API_PROXY (local preview only): serve the API under /api-proxy so a local build can read a deployed API
// without widening the API's CORS list. Unset in production.
const proxy = process.env.DEV_API_PROXY;
// No CSP: Privy's login runs in iframes and scripts from its own origins. These three are safe everywhere.
const headers = [{ key: "X-Content-Type-Options", value: "nosniff" }, { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" }];
export default {
  reactStrictMode: true,
  async headers() { return [{ source: "/:path*", headers }]; },
  ...(proxy ? { async rewrites() { return [{ source: "/api-proxy/:path*", destination: `${proxy}/:path*` }]; } } : {}),
};
