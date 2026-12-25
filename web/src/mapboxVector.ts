// Mapbox Outdoors drawn live from vector tiles (Arwin, 25 Dec 2026: "far nicer and more modern";
// Mapbox, not OpenFreeMap, for the trail and contour detail). MapLibre doesn't resolve mapbox://
// addresses, so they are rewritten to the HTTPS ones Mapbox documents for MapLibre
// (docs.mapbox.com/help/dive-deeper/mapbox-in-maplibre).
import type { RequestParameters, StyleSpecification } from 'maplibre-gl';

declare const __MAPBOX_TOKEN__: string;
const token = __MAPBOX_TOKEN__;

export function fromMapbox(url: string): RequestParameters {
  if (!url.startsWith('mapbox://')) return { url };
  const q = `access_token=${token}`;
  if (url.startsWith('mapbox://sprites/')) {
    const m = url.match(/^mapbox:\/\/sprites\/([^/]+)\/([^@.]+)(@2x)?\.(json|png)$/);
    if (m) return { url: `https://api.mapbox.com/styles/v1/${m[1]}/${m[2]}/sprite${m[3] ?? ''}.${m[4]}?${q}` };
  }
  if (url.startsWith('mapbox://fonts/')) return { url: url.replace('mapbox://fonts/', 'https://api.mapbox.com/fonts/v1/') + `?${q}` };
  return { url: url.replace('mapbox://', 'https://api.mapbox.com/v4/') + `.json?secure&${q}` };
}

const OUTDOORS = `https://api.mapbox.com/styles/v1/mapbox/outdoors-v12?access_token=${token}`;

// Mapbox's styles carry properties MapLibre doesn't have (lighting, elevation of symbols, slots);
// they are dropped per property, against MapLibre's own style reference, so the layer still draws
type Spec = Record<string, Record<string, unknown>>;
function fit(st: StyleSpecification, spec: Spec): StyleSpecification {
  const keep = (o: Record<string, unknown> | undefined, ref: Record<string, unknown> | undefined) =>
    o && Object.fromEntries(Object.entries(o).filter(([k]) => !ref || k in ref));
  const layers = st.layers.map(l => {
    const { slot: _slot, ...rest } = l as typeof l & { slot?: string };
    const r = rest as Record<string, unknown> & { type: string; paint?: Record<string, unknown>; layout?: Record<string, unknown> };
    return { ...r, paint: keep(r.paint, spec[`paint_${r.type}`]), layout: keep(r.layout, spec[`layout_${r.type}`]) };
  }).filter(l => `paint_${l.type}` in spec) as StyleSpecification['layers'];
  return { ...st, layers };
}

// fetched once, as early as possible, so the map can draw it as soon as its own style has loaded
let pending: Promise<StyleSpecification | null> | null = null;
export function outdoorsStyle(): Promise<StyleSpecification | null> {
  if (!token) return Promise.resolve(null);
  pending ??= Promise.all([
    // a style request that hangs (a VPN, a captive portal) gives up rather than leave the map blank
    fetch(OUTDOORS, { signal: AbortSignal.timeout(10000) }).then(r => (r.ok ? r.json() : null), () => null),
    import('@maplibre/maplibre-gl-style-spec').then(m => m.latest as unknown as Spec, () => null),
  ]).then(([st, spec]) => (st && spec ? fit(st, spec) : st));
  return pending;
}
