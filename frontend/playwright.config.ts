import { defineConfig, devices } from "@playwright/test";

/** Smoke e2e. Requires the API in mock mode and the frontend running (make dev-mock). */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:3000",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] }, testIgnore: /screenshots/ },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testIgnore: /screenshots/ },
    { name: "screenshots", use: { ...devices["Desktop Chrome"] }, testMatch: /screenshots/ },
  ],
});
