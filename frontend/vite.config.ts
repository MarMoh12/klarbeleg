import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const backend = process.env.BACKEND_URL ?? 'http://localhost:8090'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Eingebettete Schriften würde die Content Security Policy blockieren.
  build: { assetsInlineLimit: 0 },
  server: { port: 5190, proxy: { '/api': backend } },
})
