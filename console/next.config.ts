import type { NextConfig } from "next";

// The console listens on localhost:3000, the banks' CORS origin (SPEC_DECISIONS 19, 64).
// agentRules and agentUpgrade are off so `next dev` writes no AGENTS.md into the repository
// (SPEC_DECISIONS 64). The Compose image and CI build with CONSOLE_STANDALONE=1, which gives the
// self-contained server the image runs; `npm start` serves the plain build (SPEC_DECISIONS 68).
const nextConfig: NextConfig = {
  output: process.env.CONSOLE_STANDALONE === "1" ? "standalone" : undefined,
  reactStrictMode: true,
  poweredByHeader: false,
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
