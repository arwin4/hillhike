// Three real loops (two London, one New York), their relief images and one loop's profile,
// cut from the site data so stories look like the site. Regenerate by copying from site/data.
import raw from './fixtures.json';
import type { Area, Loop, LoopDetail, Relief } from '../data';
import type { FoundLoop } from '../search';

export const areas = raw.areas as unknown as Area[];
export const loops = raw.loops as unknown as Loop[];
export const reliefs = raw.reliefs as unknown as Record<string, Relief>;
export const detail = raw.detail as unknown as LoopDetail;
export const reliefOf = (l: Loop) => (l.relief ? reliefs[l.relief] : undefined);

// a loop as the on-device search returns it
export const made: FoundLoop = {
  ...loops[0], id: 'made-1', region: 'New loop 1 near Dorking', kind: 'car park', name: 'Zig Zag Car Park',
  ele: detail.ele, score: 0, startKind: 'parking', startName: 'Zig Zag Car Park', startKm: 2.7,
  recipe: { lat: 51.23, lon: -0.33, minKm: 10, maxKm: 20, seed: 3, v: 'london@1', s: 's4' } as FoundLoop['recipe'],
};
