import { defineConfig, devices } from "@playwright/test";

/**
 * Browser tests run against a live server that serves the built UI (default http://127.0.0.1:8010).
 * Start one first, with sign-in required and an administrator account, for example:
 *
 *   cd backend && AUTH_REQUIRED=1 JWT_SECRET=<32+ random chars> BOOTSTRAP_ADMIN_USERNAME=admin \
 *     BOOTSTRAP_ADMIN_PASSWORD=<password> python -m linkage serve --port 8010
 *
 * then `E2E_USER=admin E2E_PASSWORD=<password> npm run e2e`. Screenshots go to E2E_SHOTS (default: e2e/screenshots, git-ignored).
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:8010",
    trace: "retain-on-failure",
    reducedMotion: "reduce", // no entrance animations: screenshots and contrast scans see the final state
    ...devices["Desktop Chrome"],
    channel: process.env.E2E_CHANNEL || undefined, // E2E_CHANNEL=chrome uses an installed Chrome instead of the downloaded Chromium
  },
});
