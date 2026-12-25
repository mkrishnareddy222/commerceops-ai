import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
  },
  // VITE_API_BASE_URL is injected at build time via the VITE_ prefix
  // (Vite exposes all VITE_* vars to import.meta.env automatically).
  // Set it as a build-arg in Docker or as an environment variable on Render.
})
