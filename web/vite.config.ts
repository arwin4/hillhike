import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The Mapbox token is read from HILLHIKE_MAPBOX_TOKEN at build time (set on Render, never
// committed); without it the map draws its own relief background.
export default defineConfig({
  plugins: [react()],
  base: '/',
  define: { __MAPBOX_TOKEN__: JSON.stringify(process.env.HILLHIKE_MAPBOX_TOKEN?.trim() ?? '') },
  build: { outDir: 'dist', chunkSizeWarningLimit: 1500 },
});
