import { defineConfig } from '@playwright/test'

// Start the backend (port 8000) and `npm run dev` first. See README "Testing".
export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  use: { baseURL: process.env.E2E_URL || 'http://localhost:5173', screenshot: 'only-on-failure', launchOptions: process.env.E2E_CHROMIUM ? { executablePath: process.env.E2E_CHROMIUM } : {} },
  projects: [{ name: 'desktop', use: { viewport: { width: 1360, height: 860 } } }, { name: 'mobile', use: { viewport: { width: 390, height: 800 } } }],
})
