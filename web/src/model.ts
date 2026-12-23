// Types and small helpers shared by the app's screens.
import { roundDist } from './units';
import type { FoundLoop } from './search';
import type { Loop, LngLat } from './data';

export type Locating = 'idle' | 'asking' | 'denied' | 'failed';
// where the list measures from: the visitor's own position, or a place they searched for
export type Here = { at: LngLat; label: string; mine: boolean };
export type Filters = { len: '' | 'u10' | '10-15' | '15-25' | 'o25'; climb: number[] /* steepness grades (GRADES), none = any */ };

// Steepness grades, one language for cards, filters and generating (Arwin, 23 Dec: four levels,
// shown as four bars). Metres of climbing per km; the cut-offs split the live loops 32/44/55/17.
export const GRADES = [{ name: 'Rolling', from: 0 }, { name: 'Hilly', from: 25 }, { name: 'Steep', from: 35 }, { name: 'Very steep', from: 50 }] as const;
export const gradeOf = (mPerKm: number) => GRADES.reduce((g, x, i) => (mPerKm >= x.from ? i : g), 0);

// the selected loop lives in the URL (?loop=london-3), so it can be shared and Back works
export type Sheet = 'full' | 'half' | 'closed';

export const loopFromUrl = () => new URLSearchParams(location.search).get('loop');
export const areaFromUrl = () => new URLSearchParams(location.search).get('area');
// the byline names the hill area; the start's own name (often a car park) says little
export const title = (l: Loop) => l.region;
export const FAR_KM = 80;
export const LEN: Record<Filters['len'], [number, number]> = { '': [0, 1e9], u10: [0, 10], '10-15': [10, 15], '15-25': [15, 25], o25: [25, 1e9] };
export const LENS = ['u10', '10-15', '15-25', 'o25'] as const;
// the same bands, short enough for one segmented row (the unit goes in the row's label)
export const lenShort = (k: Exclude<Filters['len'], ''>) => { const [lo, hi] = LEN[k];
  return lo === 0 ? `<${roundDist(hi)}` : hi > 1e8 ? `${roundDist(lo)}+` : `${roundDist(lo)}–${roundDist(hi)}`; };
// lengths for a search on the device (made loops are 5–30 km)
// where a made loop starts, in the words and signs of the precomputed loops
export const startOf = (l: FoundLoop) => ({
  kind: l.startKind === 'parking' ? 'car park' : l.startKind === 'station' ? 'station' : '',
  name: l.startName || (l.startKind === 'parking' ? 'Car park' : l.startKind === 'station' ? 'Station' : l.startKind === 'point' ? 'Your start point' : 'Path junction'),
});
export type Spec = { len: 'short' | 'mid' | 'long'; climb: Filters['climb']; exact: boolean };
/** does a loop's climbing fall in the picked grades (none picked: any)? */
export const inGrades = (mPerKm: number, picked: number[]) => !picked.length || picked.includes(gradeOf(mPerKm));
/** "rolling or hilly", for one-line summaries */
export const gradesText = (picked: number[]) => picked.length && picked.length < GRADES.length ? picked.map(i => GRADES[i].name.toLowerCase()).join(' or ') : 'any steepness';
export const SPEC_KM: Record<Spec['len'], [number, number]> = { short: [5, 10], mid: [10, 20], long: [20, 30] };
// the generate step starts from the list's filters, but changing it never changes them
export const specFrom = (f: Filters): Spec => ({ len: f.len === 'u10' ? 'short' : f.len === 'o25' ? 'long' : 'mid', climb: f.climb, exact: false });

export const boxAround = (pts: LngLat[]): [LngLat, LngLat] => [
  [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1]))],
  [Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))]];
