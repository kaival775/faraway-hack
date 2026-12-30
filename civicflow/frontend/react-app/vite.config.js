import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const backend = 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': { target: backend, changeOrigin: true },
      '/auth': { target: backend, changeOrigin: true },
      '/sessions': { target: backend, changeOrigin: true },
      '/documents': { target: backend, changeOrigin: true },
      '/search': { target: backend, changeOrigin: true },
      '/chat': { target: backend, changeOrigin: true },
      '/telegram': { target: backend, changeOrigin: true },
      '/start': { target: backend, changeOrigin: true },
      '/forms': { target: backend, changeOrigin: true },
      '/health': { target: backend, changeOrigin: true },
      '/uploads': { target: backend, changeOrigin: true },
      '/ws': { target: 'ws://localhost:8000', ws: true },
    }
  }
})
