/// <reference types="vitest/config" />
import { fileURLToPath, URL } from 'node:url'

import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// One .env at the repo root is shared by the backend, docker compose and Vite.
const envDir = fileURLToPath(new URL('..', import.meta.url))

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, envDir, '')
  const apiTarget = `http://${env.API_HOST ?? '127.0.0.1'}:${env.API_PORT ?? '8000'}`

  return {
    envDir,
    plugins: [react(), tailwindcss()],
    build: {
      rolldownOptions: {
        output: {
          // Stable vendor chunks: cached across deploys and each well under the 500 kB warning.
          codeSplitting: {
            groups: [
              {
                name: 'vendor-react',
                test: /node_modules[\\/](react|react-dom|scheduler|react-router)[\\/]/,
              },
              { name: 'vendor-radix', test: /node_modules[\\/](radix-ui|@radix-ui)[\\/]/ },
              { name: 'vendor-query', test: /node_modules[\\/]@tanstack[\\/]/ },
              {
                name: 'vendor-forms',
                test: /node_modules[\\/](zod|react-hook-form|@hookform)[\\/]/,
              },
            ],
          },
        },
      },
    },
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    server: {
      port: 5173,
      strictPort: true,
      // Same-origin in development: no CORS, cookies work as in production.
      proxy: {
        '/api': { target: apiTarget, changeOrigin: false },
        '/health': { target: apiTarget, changeOrigin: false },
      },
    },
    test: {
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts'],
      css: false,
      restoreMocks: true,
      // Route tests render the whole app; slow laptops need more than the 5 s default.
      testTimeout: 20_000,
      // One jsdom per worker: more than two starve an 8 GB laptop (a four-worker run with the
      // backend suite crashed the session) and cold route imports then miss the findBy timeout.
      maxWorkers: 2,
    },
  }
})
