import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

function proxyTarget(raw: string | undefined): string {
  const value = (raw || 'http://127.0.0.1:8000').replace(/\/$/, '')
  return value.replace(/\/api\/v1$/, '')
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = proxyTarget(env.VITE_API_BASE_URL)
  const apiProxy = {
    '/api': {
      target,
      changeOrigin: true,
    },
  }
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: true,
      port: 5173,
      proxy: apiProxy,
    },
    preview: {
      host: true,
      port: 4173,
      proxy: apiProxy,
    },
  }
})
