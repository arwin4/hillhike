// Types and small helpers shared by the app's screens.
import { fmtDist, roundDist } from './units';
import type { FoundLoop } from './search';
import type { Loop, LngLat } from './data';

export type Locating = 'idle' | 'asking' | 'denied' | 'failed';
// where the list measures from: the visitor's own position, or a place they searched for
export type Here = { at: LngLat; label: string; mine: boolean };
export type Filters = { len: '' | 'u10' | '10-15' | '15-25' | 'o25'; climb: '' | '30' | '40' };

// the selected loop lives in the URL (?loop=london-3), so it can be shared and Back works
export type Sheet = 'full' | 'half' | 'closed';

export const loopFromUrl = () => new URLSearchParams(location.search).get('loop');
export const areaFromUrl = () => new URLSearchParams(location.search).get('area');
// the byline names the hill area; the start's own name (often a car park) says little
export const title = (l: Loop) => l.region;
export const FAR_KM = 80;
export const LEN: Record<Filters['len'], [number, number]> = { '': [0, 1e9], u10: [0, 10], '10-15': [10, 15], '15-25': [15, 25], o25: [25, 1e9] };
export const lenLabel = (k: Exclude<Filters['len'], ''>) => { const [lo, hi] = LEN[k], u = fmtDist(1).split(' ')[1];
  return lo === 0 ? `Under ${roundDist(hi)} ${u}` : hi > 1e8 ? `Over ${roundDist(lo)} ${u}` : `${roundDist(lo)}–${roundDist(hi)} ${u}`; };
export const LENS = ['u10', '10-15', '15-25', 'o25'] as const;
// lengths for a search on the device (made loops are 5–30 km)
// where a made loop starts, in the words and signs of the precomputed loops
export const startOf = (l: FoundLoop) => ({
  kind: l.startKind === 'parking' ? 'car park' : l.startKind === 'station' ? 'station' : '',
  name: l.startName || (l.startKind === 'parking' ? 'Car park' : l.startKind === 'station' ? 'Station' : l.startKind === 'point' ? 'Your start point' : 'Path junction'),
});
export type Spec = { len: 'short' | 'mid' | 'long'; climb: '' | '30' | '40'; exact: boolean };
export const SPEC_KM: Record<Spec['len'], [number, number]> = { short: [5, 10], mid: [10, 20], long: [20, 30] };
// the generate step starts from the list's filters, but changing it never changes them
export const specFrom = (f: Filters): Spec => ({ len: f.len === 'u10' ? 'short' : f.len === 'o25' ? 'long' : 'mid', climb: f.climb, exact: false });

export const boxAround = (pts: LngLat[]): [LngLat, LngLat] => [
  [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1]))],
  [Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))]];
