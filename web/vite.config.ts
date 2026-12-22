/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { viteSingleFile } from 'vite-plugin-singlefile'

export default defineConfig(({ mode }) => ({
  // The preview is one self-contained page with sample data, for sharing without a backend
  plugins: mode === 'preview' ? [react(), viteSingleFile()] : [react()],
  build: { outDir: mode === 'preview' ? 'dist-preview' : 'dist' },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // Without css, stylesheets reach the palette test empty
  test: { environment: 'jsdom', setupFiles: 'src/testing/setup.ts', css: true },
}))
