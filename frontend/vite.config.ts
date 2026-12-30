import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    allowedHosts: ['.ngrok-free.app', '.ngrok-free.dev'],
    proxy: {
      '^/tunnel$': {
        target: 'http://tunnel:4040',
        changeOrigin: true,
        rewrite: () => '/api/tunnels',
        bypass: (req) => (req.method === 'GET' ? undefined : false),
      },
      '/api': {
        target: process.env.VITE_API_URL ?? 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
