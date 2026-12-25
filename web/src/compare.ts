// A page for Arwin only (not linked, noindex): the map as it is now, raster pictures from Mapbox,
// beside the same map drawn live from vector tiles, kept in step, to judge before switching.
import { Map as MlMap, setWorkerUrl, type StyleSpecification, type RequestParameters } from 'maplibre-gl';
// the worker from the build, as on the live map (without it MapLibre asks for a path that doesn't exist)
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import 'maplibre-gl/dist/maplibre-gl.css';

setWorkerUrl(workerUrl);

declare const __MAPBOX_TOKEN__: string;
const token = __MAPBOX_TOKEN__;
const TILE = devicePixelRatio > 2.2 ? 320 : 384; // as on the live map

const css = document.createElement('style');
css.textContent = `
  html, body { margin: 0; height: 100%; font: 14px system-ui, sans-serif; }
  body { display: grid; grid-template-rows: auto 1fr; }
  #bar { display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center; padding: 8px 12px; background: #F4EFE6; }
  #bar button, #bar select { font: inherit; min-height: 36px; padding: 0 10px; border: 1px solid #1E2B22; border-radius: .5rem; background: #fff; cursor: pointer; }
  #maps { display: grid; grid-template-columns: 1fr 1fr; gap: 2px; background: #1E2B22; min-height: 0; }
  @media (max-width: 700px), (orientation: portrait) { #maps { grid-template-columns: 1fr; grid-template-rows: 1fr 1fr; } }
  #a, #b { min-height: 0; }
`;
document.head.append(css);

const raster: StyleSpecification = {
  version: 8,
  sources: { mb: { type: 'raster', tileSize: TILE, maxzoom: 22, attribution: '© Mapbox © OpenStreetMap',
    tiles: [`https://api.mapbox.com/styles/v1/mapbox/outdoors-v12/tiles/512/{z}/{x}/{y}@2x?access_token=${token}`] } },
  layers: [{ id: 'mb', type: 'raster', source: 'mb' }],
};

// MapLibre doesn't resolve mapbox:// addresses; Mapbox documents the direct HTTPS ones for this
// (docs.mapbox.com/help/dive-deeper/mapbox-in-maplibre)
const fromMapbox = (url: string): RequestParameters => {
  if (!url.startsWith('mapbox://')) return { url };
  const q = `access_token=${token}`;
  if (url.startsWith('mapbox://sprites/')) {
    const m = url.match(/^mapbox:\/\/sprites\/([^/]+)\/([^@.]+)(@2x)?\.(json|png)$/);
    if (m) return { url: `https://api.mapbox.com/styles/v1/${m[1]}/${m[2]}/sprite${m[3] ?? ''}.${m[4]}?${q}` };
  }
  if (url.startsWith('mapbox://fonts/')) return { url: url.replace('mapbox://fonts/', 'https://api.mapbox.com/fonts/v1/') + `?${q}` };
  return { url: url.replace('mapbox://', 'https://api.mapbox.com/v4/') + `.json?secure&${q}` };
};

const VECTOR: Record<string, string> = {
  mapbox: `https://api.mapbox.com/styles/v1/mapbox/outdoors-v12?access_token=${token}`,
  ofm: 'https://tiles.openfreemap.org/styles/liberty',
};

const PLACES: [string, [number, number], number][] = [
  ['Posbank', [6.017, 52.03], 13], ['Groesbeek', [5.93, 51.78], 13], ['Box Hill', [-0.31, 51.255], 13],
  ['Arnhem centre', [5.91, 51.985], 14], ['Hudson Highlands', [-73.98, 41.42], 12],
];
const start = PLACES[0];
const a = new MlMap({ container: 'a', style: raster, center: start[1], zoom: start[2], attributionControl: { compact: true } });
const b = new MlMap({ container: 'b', style: VECTOR.mapbox, center: start[1], zoom: start[2], attributionControl: { compact: true },
  transformRequest: fromMapbox, validateStyle: false });

// keep the two in step, whichever one is moved
let syncing = false;
const follow = (from: MlMap, to: MlMap) => from.on('move', () => {
  if (syncing) return;
  syncing = true;
  to.jumpTo({ center: from.getCenter(), zoom: from.getZoom(), bearing: from.getBearing(), pitch: from.getPitch() });
  syncing = false;
});
follow(a, b); follow(b, a);

(document.getElementById('pick') as HTMLSelectElement).addEventListener('change', e => b.setStyle(VECTOR[(e.target as HTMLSelectElement).value]));
const places = document.getElementById('places')!;
for (const [name, at, z] of PLACES) {
  const btn = document.createElement('button');
  btn.type = 'button'; btn.textContent = name;
  btn.addEventListener('click', () => a.jumpTo({ center: at, zoom: z }));
  places.append(btn, ' ');
}
document.getElementById('tilt')!.addEventListener('click', () => a.easeTo({ pitch: a.getPitch() > 1 ? 0 : 52 }));
