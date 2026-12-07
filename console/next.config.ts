import type { NextConfig } from "next";

// The console listens on localhost:3000, the banks' CORS origin (SPEC_DECISIONS 19, 64).
// agentRules and agentUpgrade are off so `next dev` writes no AGENTS.md into the repository
// (SPEC_DECISIONS 64).
const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
