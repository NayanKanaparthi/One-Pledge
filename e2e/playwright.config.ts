// Playwright for the nine demo scenes against the layer 3 stack (SPEC 9; SPEC_DECISIONS 30, 41,
// 116, 117). One worker, Chromium only, specs in scene order through a chain of projects: each
// project runs one spec and depends on the one before it, so a failed scene skips the later ones.
// Traces and videos are off, so no typed password and no bearer token is stored in a report.
import { defineConfig, devices } from "@playwright/test";

const ORDER = ["scene1", "scene2", "scene3", "scene4", "scene5", "cross-bank"] as const;

export default defineConfig({
  testDir: ".",
  testMatch: /.*\.spec\.ts$/,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: true,
  timeout: 10 * 60 * 1000,
  expect: { timeout: 30 * 1000 },
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  use: {
    baseURL: process.env.CONSOLE_URL ?? "http://localhost:3000",
    trace: "off",
    video: "off",
    screenshot: "only-on-failure",
    ...devices["Desktop Chrome"],
  },
  projects: ORDER.map((name, index) => ({
    name,
    testMatch: new RegExp(`(^|/)${name}\\.spec\\.ts$`),
    dependencies: index === 0 ? [] : [ORDER[index - 1]!],
  })),
});
