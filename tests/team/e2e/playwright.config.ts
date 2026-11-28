import { defineConfig, devices } from '@playwright/test';
// Run order matters little (each test creates and cleans its own data), but the DB is shared -> 1 worker.
export default defineConfig({
  testDir: '.',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  workers: 1,
  fullyParallel: false,
  reporter: [['list'], ['html', { outputFolder: 'report', open: 'never' }], ['json', { outputFile: 'results/results.json' }]],
  use: {
    baseURL: process.env.NB_URL ?? 'http://127.0.0.1:8000',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    ignoreHTTPSErrors: true,
    // Route the browser through OWASP ZAP (passive scan) when ZAP_PROXY is set, e.g. http://127.0.0.1:8090
    proxy: process.env.ZAP_PROXY ? { server: process.env.ZAP_PROXY } : undefined,
    launchOptions: { args: process.env.ZAP_PROXY ? ['--proxy-bypass-list=<-loopback>'] : [] },
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    { name: 'chromium', testMatch: /tests\/.*\.spec\.ts/, use: { ...devices['Desktop Chrome'] }, dependencies: ['setup'] },
  ],
});
