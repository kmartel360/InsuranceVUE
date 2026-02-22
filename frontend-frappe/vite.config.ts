import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import Icons from 'unplugin-icons/vite'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [
    vue(),
    Icons({ compiler: 'vue3', autoInstall: true }),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  optimizeDeps: {
    // frappe-ui and its deps ship as CJS — force esbuild to pre-bundle them
    // so Vite can synthesise the missing `default` exports
    include: [
      'highlight.js',
      'highlight.js/lib/core',
      'feather-icons',
      'interactjs',
      'debug',
      'debug/src/browser',
      'dayjs',
      'slugify',
    ],
  },
  server: {
    port: 5174,
    proxy: {
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
    },
  },
})
