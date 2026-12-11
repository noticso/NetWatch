import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// Backend address for the dev proxy; override with NETWATCH_BACKEND_URL.
const backendUrl = process.env.NETWATCH_BACKEND_URL ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/backend-api': {
        target: backendUrl,
        ws: true,
        rewrite: (path) => path.replace(/^\/backend-api/, ''),
      },
    },
  },
});
