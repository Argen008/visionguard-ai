import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

function proxyTarget(raw: string | undefined): string {
  const value = (raw || 'http://localhost:8000').replace(/\/$/, '')
  return value.replace(/\/api\/v1$/, '')
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      proxy: {
        '/api/v1': {
          target: proxyTarget(env.VITE_API_BASE_URL),
          changeOrigin: true,
        },
      },
    },
    preview: {
      port: 4173,
      proxy: {
        '/api/v1': {
          target: proxyTarget(env.VITE_API_BASE_URL),
          changeOrigin: true,
        },
      },
    },
  }
})
