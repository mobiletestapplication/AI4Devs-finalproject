import { defineConfig, devices } from '@playwright/test';

// E2E contra la pila de compose.e2e.yaml (fe-01-watchlist, design W8): proveedor de ficheros
// y fecha fija. Un solo worker, porque todos los tests comparten la única cartera.
export default defineConfig({
  testDir: './e2e',
  globalSetup: './e2e/preparar.ts',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI
    ? [['list'], ['json', { outputFile: 'test-results/playwright.json' }]]
    : [['list']],
  outputDir: 'test-results/artefactos',
  use: {
    baseURL: process.env.E2E_URL ?? 'http://localhost:8090',
    trace: 'retain-on-failure',
    video: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
