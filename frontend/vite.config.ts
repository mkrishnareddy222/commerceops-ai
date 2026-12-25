import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
  },
  define: {
    // Fallback so the bundle always has a valid backend URL even if
    // VITE_API_BASE_URL is not set in the environment at build time.
    'import.meta.env.VITE_API_BASE_URL': JSON.stringify(
      process.env.VITE_API_BASE_URL ?? 'https://commerceops-backend-mna0.onrender.com'
    ),
  },
})
