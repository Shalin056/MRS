import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // In development the browser calls /api on the Vite server, which forwards
    // to the gateway: same origin, so no CORS setup is needed.
    proxy: { '/api': process.env.VITE_GATEWAY_URL ?? 'http://localhost:4000' },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
    include: ['src/**/*.test.{js,jsx}'], // e2e/ holds the real-browser tests (Playwright), not these
  },
});
