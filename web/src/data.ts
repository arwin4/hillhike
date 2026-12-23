// The app's data is static JSON written by scripts/export_web_data.py.

export type LngLat = [number, number];

export interface Area {
  id: string;
  title: string;
  bounds: [LngLat, LngLat];
  loops: number;
}

export interface Loop {
  id: string;
  area: string;
  n: number;
  name: string;
  kind: string;
  region: string;
  km: number;
  gain: number;
  gain_per_km: number;
  /** trial quality score 0–100 and up to two short reasons (Top pick, behind a flag) */
  q?: number;
  qwhy?: string[];
  paved: number;
  drive_min: number | null;
  start: LngLat;
  bbox: [number, number, number, number];
  line: LngLat[];
  gpx: string | null;
  relief: string | null;
}

export interface Relief {
  img: string;
  bounds: [LngLat, LngLat];
}

export interface Index {
  schema_version: number;
  areas: Area[];
  reliefs: Record<string, Relief>;
  loops: Loop[];
  /** how far a length class's leader must be ahead of its runner-up to be a Top pick */
  top_pick_margin?: number;
}

export interface LoopDetail {
  id: string;
  line: LngLat[];
  ele: number[];
  /** runs of [from_m, class, source] along the whole line; missing until a loop's surface is matched */
  surface?: SurfaceRun[];
}
export type SurfaceRun = [number, 'paved' | 'gravel' | 'earth', 'tag' | 'guess'];

/** The paved runs of a loop cut out of its line, for marking tarmac on the map. */
export function pavedStretches(line: LngLat[], surface: SurfaceRun[] | undefined): LngLat[][] {
  if (!surface?.length || line.length < 2) return [];
  const at = [0];
  for (let i = 1; i < line.length; i++) at.push(at[i - 1] + distanceKm(line[i - 1], line[i]) * 1000);
  const total = at[at.length - 1], out: LngLat[][] = [];
  surface.forEach(([from, kind], k) => {
    if (kind !== 'paved') return;
    const to = k + 1 < surface.length ? surface[k + 1][0] : total;
    const part = line.filter((_, i) => at[i] >= from && at[i] <= to);
    if (part.length >= 2) out.push(part);
  });
  return out;
}

export async function loadIndex(): Promise<Index> {
  const res = await fetch('/data/index.json');
  if (!res.ok) throw new Error(`index.json: ${res.status}`);
  return res.json();
}

const details = new Map<string, Promise<LoopDetail>>();
export function loadLoop(id: string): Promise<LoopDetail> {
  let p = details.get(id);
  if (!p) {
    p = fetch(`/data/loops/${id}.json`).then(r => {
      if (!r.ok) throw new Error(`${id}: ${r.status}`);
      return r.json();
    });
    p.catch(() => details.delete(id));
    details.set(id, p);
  }
  return p;
}

/** Great-circle distance in km. */
export function distanceKm(a: LngLat, b: LngLat): number {
  const R = 6371, rad = Math.PI / 180;
  const dLat = (b[1] - a[1]) * rad, dLng = (b[0] - a[0]) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

// Phones get the bottom sheet. Width alone isn't enough: Chrome's "desktop site" mode and some
// in-app browsers report a desktop-wide viewport on a portrait phone (Arwin's Android, 23 Dec).
// Keep in step with the @media rule in styles.css.
export const SHEET_QUERY = '(max-width: 759px), (pointer: coarse) and (orientation: portrait)';
export const isSheet = () => matchMedia(SHEET_QUERY).matches;


// Where the visitor probably is, from the time zone alone (no permission, nothing sent), so the
// first view opens on the nearest area rather than whichever comes first in the index.
const ZONES: Record<string, LngLat> = {
  'Europe/London': [-0.13, 51.5], 'Europe/Dublin': [-6.26, 53.35], 'Europe/Amsterdam': [4.9, 52.37], 'Europe/Brussels': [4.35, 50.85],
  'Europe/Luxembourg': [6.13, 49.6], 'Europe/Paris': [2.35, 48.86], 'Europe/Berlin': [10.4, 51.2], 'Europe/Zurich': [8.54, 47.37],
  'Europe/Vienna': [16.37, 48.21], 'Europe/Copenhagen': [12.57, 55.68], 'Europe/Madrid': [-3.7, 40.42], 'Europe/Rome': [12.5, 41.9],
  'America/New_York': [-74, 40.71], 'America/Toronto': [-79.38, 43.65], 'America/Montreal': [-73.57, 45.5], 'America/Chicago': [-87.63, 41.88],
  'America/Denver': [-104.99, 39.74], 'America/Los_Angeles': [-118.24, 34.05], 'America/Vancouver': [-123.12, 49.28],
  'Australia/Melbourne': [144.96, -37.81], 'Australia/Sydney': [151.21, -33.87],
};
const REGIONS: Record<string, LngLat> = { Europe: [4.9, 52.37], America: [-74, 40.71], Australia: [144.96, -37.81] };
export function guessHome(): LngLat | null {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone ?? '';
    return ZONES[tz] ?? REGIONS[tz.split('/')[0]] ?? null;
  } catch { return null; }
}
export const areaCentre = (a: Area): LngLat => [(a.bounds[0][0] + a.bounds[1][0]) / 2, (a.bounds[0][1] + a.bounds[1][1]) / 2];
export function nearestArea(areas: Area[]): Area | undefined {
  const home = guessHome();
  if (!home) return areas[0];
  return [...areas].sort((a, b) => distanceKm(home, areaCentre(a)) - distanceKm(home, areaCentre(b)))[0];
}
