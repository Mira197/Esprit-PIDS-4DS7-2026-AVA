import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'
import { fileURLToPath } from 'url'

// ✅ nécessaire pour __dirname en ESM
const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],

  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },

  // ✅ 🔥 IMPORTANT → fusion BO4 + BO5
  server: {
    proxy: {
      // 👉 FastAPI (BO5)
      '/api/bo5': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },

      // 👉 Node backend (BO4 + autres routes)
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
    },
  },

  // ✅ support fichiers assets (Farah)
  assetsInclude: ['**/*.svg', '**/*.csv'],
})