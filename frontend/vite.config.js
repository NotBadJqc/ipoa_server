import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import ui from '@nuxt/ui/vite'

export default defineConfig({
  plugins: [
    vue(),
    ui({
      // 深色模式由 src/stores/theme.js 手动切换 html.dark class（同时维护 data-theme 供首页样式）
      colorMode: false,
      ui: {
        colors: {
          primary: 'teal',
          neutral: 'slate',
        },
      },
      icon: {
        clientBundle: { scan: true },
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:5002',
      '/files': 'http://127.0.0.1:5002',
    },
  },
  build: { outDir: 'dist' },
})
