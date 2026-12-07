import type { NextConfig } from "next";

// The console listens on localhost:3000, the banks' CORS origin (SPEC_DECISIONS 19, 64).
// agentRules and agentUpgrade are off so `next dev` writes no AGENTS.md into the repository
// (SPEC_DECISIONS 64). The Compose image and CI build with CONSOLE_STANDALONE=1, which gives the
// self-contained server the image runs; `npm start` serves the plain build (SPEC_DECISIONS 68).
// The browser calls each bank at these public base URLs, inlined at build time (SPEC_DECISIONS 8,
// 71). The defaults are the stack's published ports (infra/compose.services.yaml); the image build
// sets the same values as build arguments. URLs only, never a key.
export const BANK_URL_DEFAULTS = {
  NEXT_PUBLIC_BANK_HARBOR_URL: "http://127.0.0.1:8101",
  NEXT_PUBLIC_BANK_NORTHGATE_URL: "http://127.0.0.1:8102",
  NEXT_PUBLIC_BANK_CALDER_URL: "http://127.0.0.1:8103",
};

const nextConfig: NextConfig = {
  env: Object.fromEntries(
    Object.entries(BANK_URL_DEFAULTS).map(([name, url]) => [name, process.env[name] || url]),
  ),
  output: process.env.CONSOLE_STANDALONE === "1" ? "standalone" : undefined,
  reactStrictMode: true,
  poweredByHeader: false,
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
