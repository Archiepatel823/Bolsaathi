import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests',
  use: {baseURL:'http://localhost:5173', channel:'chrome', headless:true,
    launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}},
  workers: 1,
});
