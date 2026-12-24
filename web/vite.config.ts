import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The Mapbox token is read from HILLHIKE_MAPBOX_TOKEN at build time (set on Render, never
// committed); without it the map draws its own relief background.
const FEEDBACK_URL = '';

export default defineConfig({
  plugins: [react()],
  base: '/',
  define: {
    __MAPBOX_TOKEN__: JSON.stringify(process.env.HILLHIKE_MAPBOX_TOKEN?.trim() ?? ''),
    // the feedback Worker (feedback/ in the repo); HILLHIKE_FEEDBACK_URL overrides it, '' hides the forms
    __FEEDBACK_URL__: JSON.stringify(process.env.HILLHIKE_FEEDBACK_URL?.trim() ?? FEEDBACK_URL),
  },
  // compare-map.html: a page for judging the raster map against a vector one (not linked)
  build: { outDir: 'dist', chunkSizeWarningLimit: 1500, rollupOptions: { input: { main: 'index.html', compare: 'compare-map.html' } } },
});
