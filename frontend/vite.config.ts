import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // MapLibre starts its worker as an ES module worker.
  worker: { format: 'es' },
  build: {
    // MapLibre GL and deck.gl are each ~1 MB minified (WebGL renderers); they are
    // lazy-loaded in their own chunk, so the default 500 kB warning doesn't apply.
    chunkSizeWarningLimit: 1200,
  },
  server: {
    // Same-origin API in development: /api/* is forwarded to Django, exactly as in production
    // where Django serves both the built app and the API.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
