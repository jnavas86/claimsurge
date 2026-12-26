import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  // The Python app serves the built screens from app/static.
  build: { outDir: '../app/static', emptyOutDir: true },
});
