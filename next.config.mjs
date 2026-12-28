/** @type {import('next').NextConfig} */
const nextConfig = {
  // Keep `next dev` from writing an AGENTS.md; this project's rules are in CLAUDE.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  images: {
    unoptimized: true,
  },
}

export default nextConfig
