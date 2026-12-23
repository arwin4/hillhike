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
}

export interface LoopDetail {
  id: string;
  line: LngLat[];
  ele: number[];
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

export const fmtKm = (km: number) => `${km.toFixed(1)} km`;
export const fmtAway = (km: number) => (km < 10 ? `${km.toFixed(1)} km away` : `${Math.round(km)} km away`);
