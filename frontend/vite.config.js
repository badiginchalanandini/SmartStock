import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],

  build: {
    // No source maps in production — prevents leaking source code
    sourcemap: false,

    // Raise the warning threshold slightly; we split below so it shouldn't trigger
    chunkSizeWarningLimit: 300,

    rollupOptions: {
      output: {
        // Manual chunk splitting to keep each bundle small
        manualChunks(id) {
          // React core
          if (id.includes('node_modules/react/') || id.includes('node_modules/react-dom/')) {
            return 'react'
          }
          // React Router
          if (id.includes('node_modules/react-router')) {
            return 'router'
          }
          // Lucide icons (tree-shakeable but still large)
          if (id.includes('node_modules/lucide-react')) {
            return 'icons'
          }
          // Axios
          if (id.includes('node_modules/axios')) {
            return 'http'
          }
          // Lodash (pulled in by recharts)
          if (id.includes('node_modules/lodash')) {
            return 'lodash'
          }
          // Recharts core
          if (id.includes('node_modules/recharts')) {
            return 'recharts'
          }
          // Everything else from node_modules goes to vendor
          if (id.includes('node_modules/')) {
            return 'vendor'
          }
        },
      },
    },
  },
})
