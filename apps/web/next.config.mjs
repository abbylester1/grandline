/** @type {import('next').NextConfig} */
// DEV_API_PROXY (local preview only): serve the API under /api-proxy so a local build can read a deployed API
// without widening the API's CORS list. Unset in production.
const proxy = process.env.DEV_API_PROXY;
export default {
  reactStrictMode: true,
  ...(proxy ? { async rewrites() { return [{ source: "/api-proxy/:path*", destination: `${proxy}/:path*` }]; } } : {}),
};
