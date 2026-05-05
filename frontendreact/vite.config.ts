import { defineConfig } from 'vite'
import path from 'path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'url'

// 🔥 nécessaire pour utiliser __dirname en ESM (BO4)
const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

export default defineConfig({
  plugins: [
    // React + Tailwind obligatoires
    react(),
    tailwindcss(),
  ],

  resolve: {
    alias: {
      // alias @ vers src
      '@': path.resolve(__dirname, './src'),
    },
  },

  // 🔥 BO4 (IMPORTANT : connexion React → backend Node)
  server: {
    proxy: {
      // BO5 (FastAPI)
      '/api/bo5': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
    },
  },

  // 🔥 BO5 (Mahdi)
  // File types to support raw imports. Never add .css, .tsx, or .ts files to this.
  assetsInclude: ['**/*.svg', '**/*.csv'],
})
