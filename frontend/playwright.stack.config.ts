import { tmpdir } from "node:os";
import { join } from "node:path";

import { defineConfig } from "@playwright/test";

const WEB_PORT = 3100;
const API_PORT = 8000;
const database = process.env.DATABASE_URL ?? `sqlite:///${join(tmpdir(), "miraat-e2e.db")}`;

// Runs the real backend with the keyword model, so no Gemini key or network is needed.
// Needs a production build first: `pnpm build && pnpm e2e:stack`.
export default defineConfig({
  testDir: "e2e/stack",
  // One database and one sign-up limit are shared, so the tests run one after another.
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  use: { baseURL: `http://localhost:${WEB_PORT}`, channel: "chrome" },
  projects: [
    { name: "mobile", use: { viewport: { width: 390, height: 844 }, hasTouch: true } },
    { name: "desktop", use: { viewport: { width: 1440, height: 900 } } },
  ],
  webServer: [
    {
      command: `PYTHONPATH=. uv run python ../scripts/create_tables.py && uv run uvicorn app.main:create_app --factory --port ${API_PORT}`,
      cwd: "../backend",
      url: `http://localhost:${API_PORT}/api/helplines`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        DATABASE_URL: database,
        ENCRYPTION_KEY: "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=",
        GEMINI_API_KEY: "unused",
        LLM_MODE: "fake",
        LANGFUSE_PUBLIC_KEY: "",
        LANGFUSE_SECRET_KEY: "",
        SENTRY_DSN: "",
      },
    },
    {
      command: `pnpm start --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
