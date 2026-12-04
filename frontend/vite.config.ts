import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Same-origin API in development: /api/* is forwarded to Django, exactly as in production
    // where Django serves both the built app and the API.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
