// Settings for the real-browser tests in e2e/ (npm run e2e).
// They need the whole site running first, e.g. `docker compose up -d` (port 8080).
// Another address can be given with E2E_URL, e.g. E2E_URL=http://localhost:5173 npm run e2e
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: 'e2e',
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0, // on GitHub, retry once in case the machine is slow
  use: {
    baseURL: process.env.E2E_URL ?? 'http://localhost:8080',
    trace: 'retain-on-failure', // keep a step-by-step recording when a test fails
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
});
