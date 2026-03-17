import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { PrimeVueResolver } from 'unplugin-vue-components/resolvers'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [
    vue(),
    tailwindcss(),

    // Auto-import Vue/Router/Pinia composables
    AutoImport({
      imports: ['vue', 'vue-router', '@vueuse/core', 'pinia'],
      vueTemplate: true,
      dts: 'src/auto-imports.d.ts',
    }),

    // Auto-register PrimeVue components + local components
    Components({
      dirs: ['src/components'],
      dts: 'src/components.d.ts',
      resolvers: [PrimeVueResolver()],
    }),
  ],

  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },

  server: {
    port: 5174,
    proxy: {
      // Auth blueprint is registered at /auth (no /api prefix) in Flask.
      // Rewrite /api/auth/* → /auth/* before forwarding so the axios
      // baseURL of '/api' doesn't break auth calls.
      '/api/auth': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        rewrite: (path: string) => path.replace(/^\/api/, ''),
      },
      // All other /api/* calls pass through as-is.
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },

  build: {
    target: 'baseline-widely-available',
    chunkSizeWarningLimit: 5000,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'vue-vendor', test: /node_modules\/(vue|vue-router|pinia)/ },
            { name: 'primevue',   test: /node_modules\/primevue/ },
          ],
        },
      },
    },
  },

  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['src/test/setup.ts'],
    include: ['src/**/*.{test,spec}.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
      exclude: ['node_modules/', 'src/test/'],
    },
  },
})
