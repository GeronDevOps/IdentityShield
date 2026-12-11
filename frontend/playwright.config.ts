import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:8080',
    browserName: 'chromium',
    launchOptions: { chromiumSandbox: true },
    viewport: { width: 1440, height: 900 },
  },
})
