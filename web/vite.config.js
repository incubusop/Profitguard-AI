import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  root: '.',
  plugins: [react()],
  // Avoid inheriting machine-level PostCSS configuration from parent folders.
  css: { postcss: { plugins: [] } },
  server: { host: '127.0.0.1', port: 5173, proxy: { '/api': 'http://127.0.0.1:3001' } },
  build: { outDir: 'dist', emptyOutDir: true },
});
