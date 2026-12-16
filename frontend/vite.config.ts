import react from '@vitejs/plugin-react'
import { loadEnv } from 'vite'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    plugins: [react()],
    server: {
      proxy: {
        '/health': { target: env.VITE_API_TARGET ?? 'http://localhost:8123', changeOrigin: true },
        '/api': {
          target: env.VITE_API_TARGET ?? 'http://localhost:8123',
          changeOrigin: true,
        },
      },
    },
    test: {
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts'],
      testTimeout: 20000,
      fileParallelism: false,
    },
  }
})
