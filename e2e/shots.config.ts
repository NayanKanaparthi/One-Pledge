// The WP16 screenshot run (SPEC_DECISIONS 138). It runs only shots/wp16.shots.ts, never a scene
// spec, and is not part of playwright.config.ts's scene chain. Traces and videos are off, as in the
// scene run, so no typed password is stored.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "shots",
  testMatch: /.*\.shots\.ts$/,
  workers: 1,
  retries: 0,
  forbidOnly: true,
  timeout: 5 * 60 * 1000,
  expect: { timeout: 60 * 1000 },
  reporter: [["list"]],
  use: {
    baseURL: process.env.CONSOLE_URL ?? "http://localhost:3000",
    trace: "off",
    video: "off",
    screenshot: "off",
    ...devices["Desktop Chrome"],
    viewport: { width: 1440, height: 900 },
  },
});
