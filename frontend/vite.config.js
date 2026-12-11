import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

// 端口与后端代理目标支持环境变量覆盖：本机 8000/5173 被其他项目占用时，
// 用 VITE_PORT / VITE_API_TARGET 指到独立端口，不改默认行为（默认仍 5173→8000）。
const port = Number(process.env.VITE_PORT || 5173)
const apiTarget = process.env.VITE_API_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port,
    strictPort: false,
    // 配合 VITE_API_MODE=http，把 /api 代理到真实 FastAPI 后端。
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: false,
      },
    },
  },
})
