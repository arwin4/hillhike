import { addProtocol } from 'maplibre-gl';

// Steepness tiles, made in the browser from the same open elevation tiles as the relief
// (Terrarium: height = R*256 + G + B/256 - 32768 m). Only slopes of 8% and more are coloured,
// in four bands whose colours get darker as the slope gets steeper (plasma-like), so the order
// reads for colour-blind visitors too. The bands are shared with the legend.
export const SLOPE_BANDS: { from: number; color: string }[] = [
  { from: 8, color: '#F6D743' }, { from: 12, color: '#F39A3B' }, { from: 18, color: '#D9485F' }, { from: 25, color: '#6A1B9A' },
];
const RGB = SLOPE_BANDS.map(b => [1, 3, 5].map(i => parseInt(b.color.slice(i, i + 2), 16)));

let added = false;
export function addSlopeProtocol(dem: string) {
  if (added) return;
  added = true;
  addProtocol('slope', async (params, abort) => {
    const [z, x, y] = params.url.replace('slope://', '').split('/').map(Number);
    const res = await fetch(dem.replace('{z}', String(z)).replace('{x}', String(x)).replace('{y}', String(y)), { signal: abort.signal });
    if (!res.ok) throw new Error(`elevation tile ${res.status}`);
    const img = await createImageBitmap(await res.blob());
    const n = img.width, c = new OffscreenCanvas(n, n), ctx = c.getContext('2d', { willReadFrequently: true })!;
    ctx.drawImage(img, 0, 0);
    const px = ctx.getImageData(0, 0, n, n), d = px.data, h = new Float32Array(n * n);
    for (let i = 0; i < n * n; i++) h[i] = d[i * 4] * 256 + d[i * 4 + 1] + d[i * 4 + 2] / 256 - 32768;
    // metres per pixel at this tile's latitude
    const lat = Math.atan(Math.sinh(Math.PI * (1 - (2 * (y + 0.5)) / 2 ** z)));
    const m = (40075016.7 * Math.cos(lat)) / (n * 2 ** z);
    for (let r = 0; r < n; r++) {
      for (let q = 0; q < n; q++) {
        const at = (rr: number, qq: number) => h[Math.min(n - 1, Math.max(0, rr)) * n + Math.min(n - 1, Math.max(0, qq))];
        const gx = (at(r, q + 1) - at(r, q - 1)) / (2 * m), gy = (at(r + 1, q) - at(r - 1, q)) / (2 * m);
        const pct = 100 * Math.hypot(gx, gy);
        let band = -1;
        for (let b = 0; b < SLOPE_BANDS.length; b++) if (pct >= SLOPE_BANDS[b].from) band = b;
        const o = (r * n + q) * 4;
        if (band < 0) { d[o + 3] = 0; continue; }
        [d[o], d[o + 1], d[o + 2]] = RGB[band];
        d[o + 3] = 255;
      }
    }
    ctx.putImageData(px, 0, 0);
    return { data: await (await c.convertToBlob({ type: 'image/png' })).arrayBuffer() };
  });
}
