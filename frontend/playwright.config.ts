import { defineConfig } from "@playwright/test";

const PORT = 3100;

// Needs a production build first: `pnpm build && pnpm e2e`.
export default defineConfig({
  testDir: "e2e",
  // These need the backend as well; see playwright.stack.config.ts.
  testIgnore: "stack/**",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  use: { baseURL: `http://localhost:${PORT}`, channel: "chrome" },
  webServer: {
    command: `pnpm start --port ${PORT}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
  },
});
