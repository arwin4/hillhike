// A compact copy of a found loop's route, carried in its share link beside the recipe, so the
// link still opens the loop after the search or the map data have changed (the recipe then
// gives another loop, or none). The copy comes from whoever made the link, not from us: it is
// checked here, shown as a shared route, and never used where a loop must be ours (the recipe
// is what "Add this loop for others" will rerun).
//
// Format "1" + base64url of zigzag varints: point count, then per point the change in lat and
// lon (1e-5 degrees, about a metre) and in elevation (metres) from the point before.
import type { LngLat } from '../data';

const TOL_M = 4;        // simplification: horizontal tolerance in metres
const TOL_Z = 1.5;      // ...and vertical, so the climbing survives
const MAX_POINTS = 6000;
const MAX_CHARS = 24000;

export interface Track { line: LngLat[]; ele: number[] }

/** Douglas-Peucker in local metres, elevation scaled so TOL_Z counts like TOL_M. */
function simplify(line: LngLat[], ele: number[]): number[] {
  const lat0 = line[0][1] * Math.PI / 180, kx = 111320 * Math.cos(lat0), ky = 110540, kz = TOL_M / TOL_Z;
  const p = line.map((q, i) => [q[0] * kx, q[1] * ky, ele[i] * kz]);
  const keep = new Uint8Array(p.length);
  keep[0] = keep[p.length - 1] = 1;
  const stack: [number, number][] = [[0, p.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop()!;
    const [ax, ay, az] = p[a], dx = p[b][0] - ax, dy = p[b][1] - ay, dz = p[b][2] - az;
    const len2 = dx * dx + dy * dy + dz * dz;
    let worst = -1, at = -1;
    for (let i = a + 1; i < b; i++) {
      const [x, y, z] = p[i];
      const t = len2 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy + (z - az) * dz) / len2)) : 0;
      const d = Math.hypot(x - ax - t * dx, y - ay - t * dy, z - az - t * dz);
      if (d > worst) { worst = d; at = i; }
    }
    if (worst > TOL_M) { keep[at] = 1; stack.push([a, at], [at, b]); }
  }
  return [...keep.keys()].filter(i => keep[i]);
}

export function encodeTrack(t: Track): string {
  const idx = simplify(t.line, t.ele);
  const out: number[] = [];
  const put = (v: number) => {
    let z = v < 0 ? -2 * v - 1 : 2 * v;
    while (z >= 0x80) { out.push((z % 0x80) | 0x80); z = Math.floor(z / 0x80); }
    out.push(z);
  };
  put(idx.length);
  let pa = 0, po = 0, pz = 0;
  for (const i of idx) {
    const a = Math.round(t.line[i][1] * 1e5), o = Math.round(t.line[i][0] * 1e5), z = Math.round(t.ele[i]);
    put(a - pa); put(o - po); put(z - pz);
    pa = a; po = o; pz = z;
  }
  let s = '';
  for (const b of out) s += String.fromCharCode(b);
  return '1' + btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

const metres = (a: LngLat, b: LngLat) => {
  const k = Math.cos((a[1] + b[1]) / 2 * Math.PI / 180);
  return Math.hypot((b[0] - a[0]) * 111320 * k, (b[1] - a[1]) * 110540);
};

/** The route from a link, or null if it is malformed or not a plausible walking loop. */
export function decodeTrack(s: string): Track | null {
  if (!s.startsWith('1') || s.length > MAX_CHARS || !/^[A-Za-z0-9_-]+$/.test(s.slice(1))) return null;
  let raw: string;
  try { raw = atob(s.slice(1).replace(/-/g, '+').replace(/_/g, '/')); } catch { return null; }
  let k = 0;
  const get = (): number | null => {
    let v = 0, mul = 1;
    for (let n = 0; n < 6; n++) {
      if (k >= raw.length) return null;
      const b = raw.charCodeAt(k++);
      v += (b & 0x7f) * mul;
      if (b < 0x80) return v % 2 ? -(v + 1) / 2 : v / 2;
      mul *= 0x80;
    }
    return null;
  };
  const n = get();
  if (n === null || n < 4 || n > MAX_POINTS) return null;
  const line: LngLat[] = [], ele: number[] = [];
  let a = 0, o = 0, z = 0;
  for (let i = 0; i < n; i++) {
    const da = get(), dn = get(), dz = get();
    if (da === null || dn === null || dz === null) return null;
    a += da; o += dn; z += dz;
    line.push([o / 1e5, a / 1e5]);
    ele.push(z);
  }
  if (k !== raw.length) return null;
  // a walk: on the globe, steps under 2 km, 1-60 km long, back where it started
  if (line.some(([lon, lat]) => Math.abs(lat) > 85 || Math.abs(lon) > 180) || ele.some(e => e < -450 || e > 9000)) return null;
  let km = 0;
  for (let i = 1; i < n; i++) {
    const d = metres(line[i - 1], line[i]);
    if (d > 2000) return null;
    km += d / 1000;
  }
  if (km < 1 || km > 60 || metres(line[0], line[n - 1]) > 200) return null;
  return { line, ele };
}

/** Length in km and climbing in metres, measured here rather than taken from the link. */
export function measure(t: Track): { km: number; gain: number } {
  let km = 0, gain = 0, lo = t.ele[0], hi = t.ele[0], up = true;
  for (let i = 1; i < t.line.length; i++) km += metres(t.line[i - 1], t.line[i]) / 1000;
  // climbing with a 1 m hysteresis, as the search counts it
  for (const e of t.ele) {
    if (up) {
      if (e > hi) hi = e;
      else if (hi - e >= 1) { gain += hi - lo; up = false; lo = e; }
    } else if (e < lo) lo = e;
    else if (e - lo >= 1) { up = true; hi = e; }
  }
  if (up) gain += hi - lo;
  return { km, gain };
}
