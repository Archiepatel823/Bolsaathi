import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests',
  testMatch: '**/*.spec.ts',
  use: {baseURL:process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:5173', channel:'chrome', headless:true,
    launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}},
  workers: 1,
});
