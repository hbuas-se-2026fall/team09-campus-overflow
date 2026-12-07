import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e-live',
  workers: 1,
  retries: 0,
  timeout: 60_000,
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:4185', ...devices['Desktop Chrome'], trace: 'off', video: 'off' },
  webServer: {
    command: 'pnpm exec vite --host 127.0.0.1 --port 4185 --strictPort',
    url: 'http://127.0.0.1:4185',
    reuseExistingServer: false,
  },
})
