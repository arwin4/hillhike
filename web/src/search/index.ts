// Loops near a place, searched on the device. A place is treated as an area: the loops start
// at the free car parks, stations and paths within 3 km that have the most hills around
// them (startKind/startName/startKm say which), not at the town centre itself. Searched on the device: the Rust search (core/, compiled to
// WebAssembly) runs in Web Workers over network tiles served from /tiles/<set>/ (built by
// `python -m hillhike tiles`). Each loop comes from one seed, so a recipe (point, lengths,
// seed, settings and data version) reproduces it exactly: that is what a share link holds.
//
//   await coverageReady; covers(lat, lon)          -> is there network data here?
//   findLoops({lat, lon, minKm, maxKm}, onLoop, signal, onProgress)
//   loopFromRecipe(recipe)                           -> the same loop again, or null
//   recipeToParam(r) / recipeFromParam(s)            -> for ?r=... links
//   shareId(loop) / loopFromShareId(id)              -> ?loop= links that survive updates:
//     the recipe plus a compact copy of the route, which is used (checked, and marked
//     fromLink) when the recipe no longer rebuilds the loop
import { decodeTrack, encodeTrack, measure } from './share';
import wasmUrl from './hillhike_core.wasm?url';
import { loadIndex, type LngLat, type Loop, type Relief } from '../data';

/** Tile sets the site serves. Add a name here once its tiles are in site/tiles/<name>/. */
/** tile sets on the server; the map app also shades their tiles to show where loops can be made */
export const SETS = ['london', 'arnhem', 'rhineruhr', 'birmingham', 'newyork', 'paris', 'washington', 'boston', 'philadelphia', 'brussels', 'montreal', 'toronto'];
/** Search settings on top of the Rust defaults; bump SETTINGS when they change. */
const SETTINGS = 's4';
const PARAMS = 'paved_penalty=8000,repair_iters=40,iters=80,max_stick_m=600,reuse_free_m=40';

export interface Recipe {
  lat: number;
  lon: number;
  minKm: number;
  maxKm: number;
  seed: number;
  /** data version: tile set name @ content hash */
  v: string;
  /** search settings version */
  s: string;
  /** from the exact point (snapped to the nearest path), not the starts near it */
  exact?: boolean;
}

export interface FoundLoop extends Loop {
  ele: number[];
  recipe: Recipe;
  score: number;
  /** where the loop starts: a free car park, a station, or a path next to the place */
  startKind: 'parking' | 'station' | 'path' | 'point';
  /** the car park's or station's name, '' if it has none */
  startName: string;
  /** straight-line km from the place that was searched to the start */
  startKm: number;
  /** the route came from a share link's copy, not from our search: show it as shared,
   *  never publish it as one of ours */
  fromLink?: boolean;
  /** the surface strip, as in published loop files: runs of [from_m, class, source], each
   *  lasting until the next starts; missing on tiles built before 23 Dec and on link copies */
  surface?: SurfaceRun[];
}

export type SurfaceRun = [number, 'paved' | 'gravel' | 'earth', 'tag' | 'guess'];

export interface Progress {
  tried: number;
  found: number;
  /** loops thrown away, by the first rule they broke */
  rejected: { paved: number; length: number; reuse: number; 'no route': number };
  done: boolean;
  /** an exact-point search found nothing there and went on with the starts nearby */
  fellBack?: boolean;
  /** loops dropped because they ran mostly on the paths of a better one already found */
  similar?: number;
  /** loops dropped because they were look-alikes of a published loop near the place */
  published?: number;
}

/** Above this share of the shorter loop on or right beside the other's paths (within about
 *  40 m), two loops count as the same walk. Tuned on Ashdown Forest, 23 Dec: loops from one
 *  car park shared 35-58%, and the pairs that looked alike to a walker were above 40%. */
export const SIMILAR = 0.4;

type Cells = { cells: Set<string>; pts: [number, number][]; km: number };
const CELL = 25;
/** The cells a line passes through, from points every 10 m along it: published lines are
 *  simplified (a vertex every ~150 m), so their vertices alone would miss most cells. */
function cellsOf(l: { line: LngLat[]; km: number }): Cells {
  const k = Math.cos(l.line[0][1] * Math.PI / 180);
  const xy = l.line.map(([lon, lat]) => [lon * 111320 * k, lat * 110540]);
  const pts: [number, number][] = [];
  for (let n = 0; n < xy.length; n++) {
    const [x, y] = xy[n];
    const [px, py] = xy[n - 1] ?? xy[n];
    const steps = Math.max(1, Math.ceil(Math.hypot(x - px, y - py) / 10));
    for (let s = n === 0 ? steps : 1; s <= steps; s++) {
      const f = s / steps;
      pts.push([Math.floor((px + (x - px) * f) / CELL), Math.floor((py + (y - py) * f) / CELL)]);
    }
  }
  return { cells: new Set(pts.map(([i, j]) => `${i},${j}`)), pts, km: l.km };
}

/** Published loops whose box comes within `km` of the point, as cells: a made loop that is a
 *  look-alike of one of these is dropped, since the published one is already on the map. */
async function publishedNear(lat: number, lon: number, km: number): Promise<Cells[]> {
  const idx = await loadIndex().catch(() => null);
  if (!idx) return [];
  const dlat = km / 110.5, dlon = km / (111.3 * Math.cos(lat * Math.PI / 180));
  return idx.loops
    .filter(l => l.line?.length > 1 && l.bbox[0] - dlon <= lon && lon <= l.bbox[2] + dlon
      && l.bbox[1] - dlat <= lat && lat <= l.bbox[3] + dlat)
    .map(cellsOf);
}
/** Share of the shorter loop's track points within one cell of the other loop's track. */
function similarity(a: Cells, b: Cells): number {
  const [s, o] = a.km <= b.km ? [a, b] : [b, a];
  let near = 0;
  for (const [i, j] of s.pts) {
    let hit = false;
    for (let di = -1; di <= 1 && !hit; di++)
      for (let dj = -1; dj <= 1 && !hit; dj++) hit = o.cells.has(`${i + di},${j + dj}`);
    if (hit) near++;
  }
  return near / s.pts.length;
}

interface TileSet {
  name: string;
  version: string;
  dlat: number;
  dlon: number;
  have: Set<string>;
  /** where loops are offered: tiles whose surroundings have complete path data (index.json
   *  "offer"; where it is missing, every tile) */
  offer: Set<string>;
}

let sets: TileSet[] = [];
export const coverageReady: Promise<void> = Promise.all(SETS.map(async name => {
  // one set that fails to load (not built yet, or a host that answers with its home page)
  // must not hide the others
  try {
    const r = await fetch(`/tiles/${name}/index.json`);
    if (!r.ok) return null;
    const j = await r.json();
    const have = new Set<string>(j.tiles.map((t: number[]) => `${t[0]}_${t[1]}`));
    return { name, version: j.version, dlat: j.tile_dlat, dlon: j.tile_dlon, have,
             offer: j.offer ? new Set<string>(j.offer.map((t: number[]) => `${t[0]}_${t[1]}`)) : have } as TileSet;
  } catch {
    return null;
  }
})).then(all => { sets = all.filter((s): s is TileSet => s !== null); });

const key = (s: TileSet, lat: number, lon: number) => `${Math.floor(lat / s.dlat)}_${Math.floor(lon / s.dlon)}`;
const setFor = (lat: number, lon: number) => sets.find(s => s.offer.has(key(s, lat, lon)));

/** Each loaded set's offered tiles as [west, south, east, north] boxes (empty until coverageReady
 *  resolves): the map shades them, and the generate step offers one region per set. */
export const offeredBoxes = () => sets.map(s => [...s.offer].map(t => {
  const [i, j] = t.split('_').map(Number);
  return [j * s.dlon, i * s.dlat, (j + 1) * s.dlon, (i + 1) * s.dlat] as [number, number, number, number];
}));

/** True where network tiles exist for the point (false until coverageReady resolves). */
export function covers(lat: number, lon: number): boolean {
  return !!setFor(lat, lon);
}

// keep in step with tile_radius_m() and tiles_around() in core/src/lib.rs
// starts can be up to 3 km from the place (START_AREA_M in core/src/tiles.rs)
const tileRadius = (maxKm: number) => Math.min(2000 + 300 * maxKm, 11000) + 3000;
function tilesAround(s: TileSet, lat: number, lon: number, r: number): string[] {
  const ry = r / 111195, rx = ry / Math.cos(lat * Math.PI / 180);
  const out: string[] = [];
  for (let i = Math.floor((lat - ry) / s.dlat); i <= Math.floor((lat + ry) / s.dlat); i++)
    for (let j = Math.floor((lon - rx) / s.dlon); j <= Math.floor((lon + rx) / s.dlon); j++)
      if (s.have.has(`${i}_${j}`)) out.push(`${i}_${j}`);
  return out;
}

async function gunzip(buf: ArrayBuffer): Promise<Uint8Array> {
  const b = new Uint8Array(buf);
  // a server may already have removed the gzip layer (Content-Encoding)
  if (b[0] !== 0x1f || b[1] !== 0x8b) return b;
  const ds = new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(ds).arrayBuffer());
}

/** The tiles around a point as one buffer: u32 count, then u32 length + bytes per tile. */
async function tileBuffer(s: TileSet, lat: number, lon: number, maxKm: number, signal?: AbortSignal) {
  const names = tilesAround(s, lat, lon, tileRadius(maxKm));
  const parts = await Promise.all(names.map(async n => {
    const r = await fetch(`/tiles/${s.name}/${n}.bin.gz`, { signal });
    if (!r.ok) throw new Error(`tile ${n}: ${r.status}`);
    return gunzip(await r.arrayBuffer());
  }));
  const total = 4 + parts.reduce((a, p) => a + 4 + p.length, 0);
  const out = new Uint8Array(total);
  const dv = new DataView(out.buffer);
  dv.setUint32(0, parts.length, true);
  let o = 4;
  for (const p of parts) { dv.setUint32(o, p.length, true); out.set(p, o + 4); o += 4 + p.length; }
  return out.buffer;
}

let wasmBytes: Promise<ArrayBuffer> | null = null;
const loadWasm = () => (wasmBytes ??= fetch(wasmUrl).then(r => r.arrayBuffer()));

interface RawLoop {
  score: number; km: number; gain: number; paved_frac: number;
  track: [number, number, number][];
  start_kind?: 'parking' | 'station' | 'path' | 'point'; start_name?: string; start_m?: number;
  surface?: SurfaceRun[];
}

// The hill-area relief images from index.json, for the card preview. Fetched once; without
// them a card just has the plain background.
let reliefs: Promise<Record<string, Relief>> | null = null;
const loadReliefs = () => (reliefs ??= loadIndex().then(i => i.reliefs ?? {}, () => ({})));

/** The smallest relief image that holds the whole loop, or null. */
function reliefFor(bbox: [number, number, number, number], rs: Record<string, Relief>): string | null {
  let best: string | null = null, bestArea = Infinity;
  for (const [key, r] of Object.entries(rs)) {
    const [[w, s], [e, n]] = r.bounds;
    if (bbox[0] < w || bbox[1] < s || bbox[2] > e || bbox[3] > n) continue;
    const area = (e - w) * (n - s);
    if (area < bestArea) { best = key; bestArea = area; }
  }
  return best;
}

function toLoop(raw: RawLoop, recipe: Recipe, rs: Record<string, Relief>): FoundLoop {
  const line: LngLat[] = raw.track.map(p => [p[1], p[0]]);
  const xs = line.map(p => p[0]), ys = line.map(p => p[1]);
  const bbox: [number, number, number, number] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  return {
    id: `r-${recipeToParam(recipe)}`,
    area: recipe.v.split('@')[0],
    n: recipe.seed,
    name: 'From your start',
    kind: '',
    region: 'From your start',
    km: Math.round(raw.km * 10) / 10,
    gain: Math.round(raw.gain),
    gain_per_km: Math.round(raw.gain / raw.km),
    paved: raw.paved_frac, // a share, as in published loops
    drive_min: null,
    start: line[0],
    bbox,
    line,
    gpx: null,
    relief: reliefFor(bbox, rs),
    ele: raw.track.map(p => p[2]),
    recipe,
    score: raw.score,
    startKind: raw.start_kind ?? 'path',
    startName: raw.start_name ?? '',
    startKm: Math.round((raw.start_m ?? 0) / 100) / 10,
    ...(raw.surface ? { surface: raw.surface } : {}),
  };
}

type Pool = { workers: Worker[]; set: TileSet };

async function startPool(lat: number, lon: number, minKm: number, maxKm: number, n: number, signal?: AbortSignal): Promise<Pool> {
  const set = setFor(lat, lon);
  if (!set) throw new Error('No network data here yet');
  const [wasm, tiles] = await Promise.all([loadWasm(), tileBuffer(set, lat, lon, maxKm, signal)]);
  const params = `${PARAMS},min_km=${minKm},max_km=${maxKm}`;
  const workers = await Promise.all(Array.from({ length: n }, () => new Promise<Worker>((ok, fail) => {
    const w = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' });
    w.onmessage = ({ data }) => data.type === 'ready' ? ok(w) : fail(new Error(data.message));
    w.onerror = e => fail(new Error(e.message));
    w.postMessage({ type: 'init', wasm, tiles, lat, lon, params });
  })));
  return { workers, set };
}

const runTrial = (w: Worker, seed: number, exact = false) => new Promise<{ loop?: RawLoop; rejected?: string }>((ok, fail) => {
  w.onmessage = ({ data }) => data.type === 'trial' ? ok(data) : fail(new Error(data.message));
  w.postMessage({ type: 'trial', seed, exact });
});

/**
 * Search loops from a point, streaming each one to onLoop as it is found. Stops after
 * `want` loops, `maxTries` seeds or `maxMs` (a dense city centre can take long and rarely
 * gives a loop), or when the signal aborts. Seeds are 1, 2, 3...: the
 * same point and lengths give the same loops on every device.
 *
 * With `exact`, the loops start at the point itself (snapped to the nearest path). If its
 * first `exactTries` seeds give no loop, the search goes on by itself from the starts near
 * the point, as without `exact`, and the progress says so (fellBack).
 *
 * Look-alikes: a loop running mostly (SIMILAR) on the paths of one already found is dropped,
 * or, if it scores better, sent with `replaces` set to the loop it should take the place of
 * (the screen decides when, e.g. not while that loop is open). Only different loops count
 * towards `want`, so the search goes on trying for those.
 */
export async function findLoops(
  q: { lat: number; lon: number; minKm: number; maxKm: number; want?: number; maxTries?: number; maxMs?: number;
       exact?: boolean; exactTries?: number },
  onLoop: (l: FoundLoop, replaces?: FoundLoop) => void,
  signal?: AbortSignal,
  onProgress?: (p: Progress) => void,
): Promise<Progress> {
  await coverageReady;
  const want = q.want ?? 5, maxTries = q.maxTries ?? 40, until = performance.now() + (q.maxMs ?? 25000);
  const n = Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 2) - 1));
  const prog: Progress = { tried: 0, found: 0, rejected: { paved: 0, length: 0, reuse: 0, 'no route': 0 }, done: false, similar: 0, published: 0 };
  const [pool, rs, pub] = await Promise.all([startPool(q.lat, q.lon, q.minKm, q.maxKm, n, signal), loadReliefs(),
    publishedNear(q.lat, q.lon, q.maxKm / 2 + 6)]);
  const kept: { l: FoundLoop; c: Cells }[] = [];
  const offer = (l: FoundLoop) => {
    const c = cellsOf(l);
    if (pub.some(p => similarity(c, p) > SIMILAR)) {
      prog.published = (prog.published ?? 0) + 1;   // not counted toward `want`: the search goes on
      return;
    }
    const twin = kept.find(k => similarity(c, k.c) > SIMILAR);
    if (!twin) {
      kept.push({ l, c });
      prog.found++;
      onLoop(l);
    } else if (l.score > twin.l.score) {
      const old = twin.l;
      twin.l = l;
      twin.c = c;
      onLoop(l, old);
    } else {
      prog.similar = (prog.similar ?? 0) + 1;
    }
  };
  const stop = () => pool.workers.forEach(w => w.terminate());
  signal?.addEventListener('abort', stop, { once: true });
  const base = { lat: q.lat, lon: q.lon, minKm: q.minKm, maxKm: q.maxKm, v: `${pool.set.name}@${pool.set.version}`, s: SETTINGS };
  const run = async (exact: boolean, tries: number) => {
    let next = 1;
    await Promise.all(pool.workers.map(async w => {
      while (!signal?.aborted && prog.found < want && next <= tries && performance.now() < until) {
        const seed = next++;
        const r = await runTrial(w, seed, exact);
        prog.tried++;
        if (r.loop) {
          offer(toLoop(r.loop, exact ? { ...base, seed, exact } : { ...base, seed }, rs));
        } else if (r.rejected && r.rejected in prog.rejected) {
          prog.rejected[r.rejected as keyof Progress['rejected']]++;
        }
        onProgress?.({ ...prog });
      }
    }));
  };
  try {
    if (q.exact) {
      await run(true, Math.min(q.exactTries ?? 12, maxTries));
      if (prog.found === 0 && !signal?.aborted && performance.now() < until) {
        prog.fellBack = true;
        onProgress?.({ ...prog });
        await run(false, maxTries - prog.tried);
      }
    } else {
      await run(false, maxTries);
    }
  } catch (e) {
    if (!signal?.aborted) throw e;
  } finally {
    stop();
  }
  prog.done = true;
  onProgress?.({ ...prog });
  return prog;
}

/** Run a recipe again (a shared link). Null if the data or settings have changed since. */
export async function loopFromRecipe(r: Recipe, signal?: AbortSignal): Promise<FoundLoop | null> {
  await coverageReady;
  const set = setFor(r.lat, r.lon);
  if (!set || `${set.name}@${set.version}` !== r.v || r.s !== SETTINGS) return null;
  const [pool, rs] = await Promise.all([startPool(r.lat, r.lon, r.minKm, r.maxKm, 1, signal), loadReliefs()]);
  try {
    const t = await runTrial(pool.workers[0], r.seed, !!r.exact);
    return t.loop ? toLoop(t.loop, r, rs) : null;
  } finally {
    pool.workers.forEach(w => w.terminate());
  }
}

/** Compact text for a URL parameter: lat_lon_min_max_seed_version_settings. */
export function recipeToParam(r: Recipe): string {
  const f = [r.lat.toFixed(5), r.lon.toFixed(5), r.minKm, r.maxKm, r.seed, r.v, r.s];
  return (r.exact ? [...f, 'e'] : f).join('_');
}

export function recipeFromParam(p: string): Recipe | null {
  const f = p.split('_');
  if (f.length !== 7 && !(f.length === 8 && f[7] === 'e')) return null;
  const [lat, lon, minKm, maxKm, seed] = f.slice(0, 5).map(Number);
  if ([lat, lon, minKm, maxKm, seed].some(x => !Number.isFinite(x))) return null;
  const r: Recipe = { lat, lon, minKm, maxKm, seed, v: f[5], s: f[6] };
  if (f.length === 8) r.exact = true;
  return r;
}

/** The ?loop= value for a found loop: r-<recipe>~<route copy>. */
export function shareId(l: FoundLoop): string {
  return `r-${recipeToParam(l.recipe)}~${encodeTrack({ line: l.line, ele: l.ele })}`;
}

/** A loop from a ?loop=r-... value: rebuilt from its recipe while the search and data are
 *  unchanged, else drawn from the route copy in the link (checked), else null. */
export async function loopFromShareId(id: string, signal?: AbortSignal): Promise<FoundLoop | null> {
  if (!id.startsWith('r-')) return null;
  const [rp, tp] = id.slice(2).split('~');
  const recipe = recipeFromParam(rp);
  if (!recipe) return null;
  const rebuilt = await loopFromRecipe(recipe, signal).catch(() => null);
  if (rebuilt || !tp) return rebuilt;
  const t = decodeTrack(tp);
  if (!t) return null;
  const { km, gain } = measure(t);
  const xs = t.line.map(p => p[0]), ys = t.line.map(p => p[1]);
  const bbox: [number, number, number, number] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  const rs = await loadReliefs();
  const dlat = (t.line[0][1] - recipe.lat) * 110.54, dlon = (t.line[0][0] - recipe.lon) * 111.32 * Math.cos(recipe.lat * Math.PI / 180);
  return {
    id, area: recipe.v.split('@')[0], n: recipe.seed, name: 'Shared loop', kind: '', region: 'Shared loop',
    km: Math.round(km * 10) / 10, gain: Math.round(gain), gain_per_km: Math.round(gain / km),
    paved: 0, drive_min: null, start: t.line[0], bbox, line: t.line, gpx: null,
    relief: reliefFor(bbox, rs), ele: t.ele, recipe, score: 0,
    startKind: 'path', startName: '', startKm: Math.round(Math.hypot(dlat, dlon) * 10) / 10,
    fromLink: true,
  };
}

/** A GPX file for a found loop (the precomputed loops have theirs on the server). */
export function toGpx(l: FoundLoop): string {
  const pts = l.line.map((p, i) => `<trkpt lat="${p[1].toFixed(6)}" lon="${p[0].toFixed(6)}"><ele>${l.ele[i].toFixed(1)}</ele></trkpt>`).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="Too Flat" xmlns="http://www.topografix.com/GPX/1/1">
<trk><name>Too Flat loop, ${l.km} km, ${l.gain} m</name><trkseg>
${pts}
</trkseg></trk>
</gpx>
`;
}
