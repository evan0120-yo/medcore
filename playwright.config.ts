import fs from "node:fs";
import path from "node:path";

import { defineConfig } from "@playwright/test";

function resolveChromiumExecutablePath(): string | undefined {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  }
  const sharedRoot = "/opt/ms-playwright";
  if (!fs.existsSync(sharedRoot)) {
    return undefined;
  }
  const entries = fs
    .readdirSync(sharedRoot)
    .filter((name) => name.startsWith("chromium-"))
    .sort()
    .reverse();
  for (const dir of entries) {
    for (const rel of ["chrome-linux64/chrome", "chrome-linux/chrome"]) {
      const candidate = path.join(sharedRoot, dir, rel);
      if (fs.existsSync(candidate)) {
        return candidate;
      }
    }
  }
  return undefined;
}

const chromiumExecutablePath = resolveChromiumExecutablePath();

export default defineConfig({
  testDir: "./tests/e2e",
  outputDir: "./test-results",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 45_000,
  expect: {
    timeout: 10_000,
  },
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:5174",
    locale: "zh-TW",
    headless: true,
    // 通過不截多餘圖省 token；僅失敗時於本機 .gitignore 目錄留存截圖供排錯
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    launchOptions: chromiumExecutablePath ? { executablePath: chromiumExecutablePath } : undefined,
  },
});
