import type { FoundLoop } from './search';
import { distanceKm, type LngLat } from './data';

// "Your hikes": every hike generated on this device stays here until it is removed (Arwin, 23 Dec).
// Kept with its route, not only its recipe, so it still opens after the map data is updated. One
// device only, no account; clearing the browser's data removes them, and the share link moves one.
const KEY = 'tf-mine';
const MAX = 25; // a route is about 80 kB here; 25 stays well inside the browser's 5 MB

const r5 = (n: number) => Math.round(n * 1e5) / 1e5;

export function loadMine(): FoundLoop[] {
  try { return JSON.parse(localStorage.getItem(KEY) ?? '[]') as FoundLoop[]; } catch { return []; }
}

export function saveMine(list: FoundLoop[]) {
  let keep = list.slice(-MAX).map(l => ({ ...l, line: l.line.map(([x, y]) => [r5(x), r5(y)] as LngLat), ele: l.ele.map(e => Math.round(e * 10) / 10) }));
  // a full store drops the oldest until it fits
  while (keep.length) {
    try { localStorage.setItem(KEY, JSON.stringify(keep)); return; } catch { keep = keep.slice(1); }
  }
  try { localStorage.removeItem(KEY); } catch { /* storage is off: they last this visit only */ }
}

/** Your hikes by the place they were generated around, for the search box. */
export function minePlaces(list: FoundLoop[]): { label: string; at: LngLat; n: number }[] {
  const groups: { label: string; at: LngLat; n: number }[] = [];
  for (const l of [...list].reverse()) { // newest first
    const g = groups.find(x => distanceKm(x.at, l.start) < 15);
    if (g) { g.n += 1; continue; }
    // "New loop 3 near Dorking" → Dorking; made near you or from a pin → the start's name
    const place = l.region.replace(/^New loop \d+( near )?/, '');
    groups.push({ label: place && place !== 'you' ? place : l.name || 'Your hikes', at: l.start, n: 1 });
  }
  return groups;
}
