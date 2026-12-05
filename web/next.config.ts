import { readFileSync } from "node:fs";
import path from "node:path";

import type { NextConfig } from "next";
import { PHASE_PRODUCTION_BUILD } from "next/constants";

const nextConfig: NextConfig = {
  // A self-contained server in .next/standalone: the Docker image copies only that (small image).
  output: "standalone",
  reactStrictMode: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

/**
 * Safety net: placeholder numbers must never reach the live site.
 * Vercel sets VERCEL_ENV to "production" only for the production deployment ("preview" for branches,
 * unset locally, in CI and in Docker), so only that build fails; every other build still works.
 */
function refusePlaceholderInProduction() {
  if (process.env.VERCEL_ENV !== "production") return;
  const site = JSON.parse(readFileSync(path.join(process.cwd(), "src/data/site.json"), "utf8"));
  if (site.placeholder === true) {
    throw new Error(
      'src/data/site.json still has "placeholder": true. Refusing a production build with placeholder numbers. ' +
        "Run `uv run python -m virallens.serving.web_data` after Phase E to write the real results.",
    );
  }
}

// next.config can be a function of the phase: the check runs only when building, never when serving.
export default function config(phase: string): NextConfig {
  if (phase === PHASE_PRODUCTION_BUILD) refusePlaceholderInProduction();
  return nextConfig;
}
