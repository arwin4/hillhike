import { addProtocol } from 'maplibre-gl';

// Steepness tiles, made in the browser from the same Mapterhorn tiles as the relief
// (Terrarium: height = R*256 + G + B/256 - 32768 m). Only where Mapterhorn has laser data:
// elsewhere it falls back to a 30 m satellite model that counts trees as slopes (the Veluwe,
// Arnhem and the Utrechtse Heuvelrug, 23 Dec 2026), so steepness there would mislead. Only slopes of 8% and more are coloured,
// in four bands whose colours get darker as the slope gets steeper (plasma-like), so the order
// reads for colour-blind visitors too. The bands are shared with the legend.
export const SLOPE_BANDS: { from: number; color: string }[] = [
  { from: 8, color: '#F6D743' }, { from: 12, color: '#F39A3B' }, { from: 18, color: '#D9485F' }, { from: 25, color: '#6A1B9A' },
];
const RGB = SLOPE_BANDS.map(b => [1, 3, 5].map(i => parseInt(b.color.slice(i, i + 2), 16)));

// laser data comes as zoom 15+ tiles; the coarse fallback stops at 14
const LASER_Z = 15;
let dem = '';
const tileUrl = (z: number, x: number, y: number) => dem.replace('{z}', String(z)).replace('{x}', String(x)).replace('{y}', String(y));
const probes = new Map<string, Promise<boolean>>();
function laserAtTile(x: number, y: number) {
  const k = `${x}/${y}`;
  if (!probes.has(k)) probes.set(k, fetch(tileUrl(LASER_Z, x, y)).then(r => r.ok, () => false));
  return probes.get(k)!;
}

/** Whether the elevation at this spot is laser data, so steepness can be shown there. */
export function hasLaser([lon, lat]: [number, number]) {
  const n = 2 ** LASER_Z, r = (lat * Math.PI) / 180;
  return laserAtTile(Math.floor(((lon + 180) / 360) * n), Math.floor(((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * n));
}

let added = false;
export function addSlopeProtocol(url: string) {
  dem = url;
  if (added) return;
  added = true;
  addProtocol('slope', async (params, abort) => {
    const [z, x, y] = params.url.replace('slope://', '').split('/').map(Number);
    // judged at the tile's centre: a border tile is all or nothing, which is fine at this scale
    const f = 2 ** (LASER_Z - z);
    if (!(await laserAtTile(Math.floor((x + 0.5) * f), Math.floor((y + 0.5) * f)))) return { data: (await blank()).slice(0) }; // a copy: MapLibre takes the buffer
    const res = await fetch(tileUrl(z, x, y), { signal: abort.signal });
    if (!res.ok) throw new Error(`elevation tile ${res.status}`);
    const img = await createImageBitmap(await res.blob());
    const n = img.width, c = new OffscreenCanvas(n, n), ctx = c.getContext('2d', { willReadFrequently: true })!;
    ctx.drawImage(img, 0, 0);
    const px = ctx.getImageData(0, 0, n, n), d = px.data, h = new Float32Array(n * n);
    for (let i = 0; i < n * n; i++) h[i] = d[i * 4] * 256 + d[i * 4 + 1] + d[i * 4 + 2] / 256 - 32768;
    // metres per pixel at this tile's latitude
    const lat = Math.atan(Math.sinh(Math.PI * (1 - (2 * (y + 0.5)) / 2 ** z)));
    const m = (40075016.7 * Math.cos(lat)) / (n * 2 ** z);
    // slope over about 20 m of ground, so banks, ditches and road cuttings in laser data don't speckle the map
    const k = Math.max(1, Math.round(10 / m));
    for (let r = 0; r < n; r++) {
      for (let q = 0; q < n; q++) {
        const at = (rr: number, qq: number) => h[Math.min(n - 1, Math.max(0, rr)) * n + Math.min(n - 1, Math.max(0, qq))];
        const gx = (at(r, q + k) - at(r, q - k)) / (2 * k * m), gy = (at(r + k, q) - at(r - k, q)) / (2 * k * m);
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

let empty: Promise<ArrayBuffer> | null = null;
function blank() {
  return (empty ??= new OffscreenCanvas(1, 1).convertToBlob({ type: 'image/png' }).then(b => b.arrayBuffer()));
}
