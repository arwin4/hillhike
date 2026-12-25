import { useEffect, useRef } from 'react';
import { Map as MlMap, Marker, setWorkerUrl, type ExpressionSpecification, type StyleSpecification, type GeoJSONSource, type Point, type LayerSpecification } from 'maplibre-gl';
// the map's worker is bundled as its own file; MapLibre would otherwise look for it beside the bundle
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import 'maplibre-gl/dist/maplibre-gl.css';
import './MapView.css';
import { boxAround, type Sheet } from '../model';
import { addSlopeProtocol } from './slope';
import { fromMapbox, outdoorsStyle } from '../mapboxVector';
import { coverageReady, offeredBoxes } from '../search';
import { isSheet, nearestArea, type Area, type Loop, type LoopDetail, type LngLat } from '../data';

declare const __MAPBOX_TOKEN__: string;
setWorkerUrl(workerUrl);

export type Layer = 'map' | 'satellite';
export const hasSatellite = !!__MAPBOX_TOKEN__;
export const STEEP_ZOOM = 11; // an opened loop's view; coarser than this, a pixel spans too much ground

// Elevation for relief, 3D terrain and steepness: Mapterhorn (open, no key; Arwin, 23 Dec 2026),
// national laser data where there is some, Copernicus GLO-30 elsewhere. Mapbox outdoors is the
// background when a token was set at build time; without one the map draws its own relief in
// the site's palette, so it never depends on a paid service.
const DEM = 'https://tiles.mapterhorn.com/{z}/{x}/{y}.webp';
const DEM_CREDIT = '<a href="https://mapterhorn.com/attribution">© Mapterhorn</a>';

function baseStyle(): StyleSpecification {
  const token = __MAPBOX_TOKEN__;
  addSlopeProtocol(DEM);
  const sources: StyleSpecification['sources'] = {
    // two sources over the same tiles: MapLibre renders 3D terrain best from its own source
    // zoom 14 exists everywhere (GLO-30 or laser); deeper tiles only where there is laser data
    dem: { type: 'raster-dem', tiles: [DEM], tileSize: 512, encoding: 'terrarium', maxzoom: 14, attribution: DEM_CREDIT },
    relief: { type: 'raster-dem', tiles: [DEM], tileSize: 512, encoding: 'terrarium', maxzoom: 14 },
  };
  const layers: StyleSpecification['layers'] = [PAPER];
  // low ground in warm paper, hills through moss to heather and stone; drawn from Mapterhorn, so it
  // is also the last resort when Mapbox can't be reached at all (a VPN, 25 Dec)
  layers.push({ id: 'relief', type: 'color-relief', source: 'relief', layout: { visibility: token ? 'none' : 'visible' }, paint: {
    'color-relief-opacity': 1,
    'color-relief-color': ['interpolate', ['linear'], ['elevation'],
      -10, '#CFE2EA', 0, '#EDE9DC', 40, '#E8E6D2', 120, '#D6E6C5', 250, '#BFD7AE', 450, '#D9CFB8', 900, '#C9B9A6', 2000, '#F4F1E9'],
  } });
  if (token) {
    // The map is drawn live from vector tiles (addOutdoors); these raster pictures are the fallback
    // when that style can't be loaded. They get a tile size (TILE) small enough that the 1024 px
    // @2x images are (almost) never enlarged on screen, so smooth zoom stays sharp (Arwin, 24 Dec).
    outdoorsStyle();
    sources.mapbox = { type: 'raster', tileSize: TILE, maxzoom: 18,
      tiles: [`https://api.mapbox.com/styles/v1/mapbox/outdoors-v12/tiles/512/{z}/{x}/{y}@2x?access_token=${token}`],
      attribution: '© Mapbox © OpenStreetMap contributors' };
    layers.push({ id: 'mapbox', type: 'raster', source: 'mapbox', layout: { visibility: 'none' }, paint: { 'raster-saturation': -0.15 } });
    // satellite imagery (Mapbox raster tiles), switched on by the layer switch
    sources.satellite = { type: 'raster', tileSize: TILE, maxzoom: 19,
      // the same styles endpoint as the map above: the token is known to work there (the v4 tileset
      // endpoint loaded nothing on Arwin's phone, 23 Dec)
      tiles: [`https://api.mapbox.com/styles/v1/mapbox/satellite-v9/tiles/512/{z}/{x}/{y}@2x?access_token=${token}`],
      attribution: '© Mapbox © Maxar © OpenStreetMap contributors' };
    layers.push({ id: 'satellite', type: 'raster', source: 'satellite', layout: { visibility: 'none' } });
  }
  layers.push({ id: 'shade', type: 'hillshade', source: 'relief', paint: {
    'hillshade-method': 'igor', 'hillshade-exaggeration': token ? 0.25 : 0.55,
    'hillshade-shadow-color': '#1E2B22', 'hillshade-highlight-color': '#FFFFFF', 'hillshade-accent-color': '#1E2B22',
  } });
  // steepness over the map, from zoom 11: further out a tile pixel spans too much ground to show a
  // slope, and a tile spans too much to say whether all of it has laser data
  sources.slope = { type: 'raster', tiles: ['slope://{z}/{x}/{y}'], tileSize: 512, minzoom: STEEP_ZOOM, maxzoom: 14 };
  layers.push({ id: 'slope', type: 'raster', source: 'slope', minzoom: STEEP_ZOOM, layout: { visibility: 'none' }, paint: { 'raster-opacity': 0.5, 'raster-resampling': 'linear' } });
  return { version: 8, sources, layers };
}

const PAPER: LayerSpecification = { id: 'paper', type: 'background', paint: { 'background-color': '#F4F1E9' } };

// Mapbox Outdoors, drawn live: its sources and layers go under the satellite imagery, so the
// imagery, our shading, steepness and routes all stay on top as before. Falls back to the raster
// pictures when the style can't be had.
let vectorIds: string[] = []; // the style's own visible layers, hidden under satellite
let rasterFallback = false;
// The fallback is our own relief with the Mapbox pictures over it: when Mapbox is unreachable the
// pictures stay empty and the relief shows, instead of a blank map.
function fallback(m: MlMap) {
  if (rasterFallback) return;
  rasterFallback = true;
  const sat = m.getLayoutProperty('satellite', 'visibility') === 'visible';
  for (const id of vectorIds) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', 'none');
  vectorIds = [];
  if (!m.getLayer('paper')) m.addLayer(PAPER, m.getStyle().layers[0]?.id);
  for (const id of ['relief', 'mapbox']) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', sat ? 'none' : 'visible');
}

// The style itself can load while its tiles don't (Arwin's phone behind a VPN, 25 Dec: the land
// colour drew, no water, roads or names). Fall back when the first tiles fail, or none arrive.
function watchTiles(m: MlMap, sources: string[]) {
  const ours = new Set(sources);
  let ok = false, fails = 0;
  const loaded = (e: { sourceId?: string; tile?: unknown }) => { if (e.sourceId && ours.has(e.sourceId) && e.tile) { ok = true; fails = 0; } };
  const failed = (ev: object) => { const e = ev as { sourceId?: string }; if (e.sourceId && ours.has(e.sourceId) && ++fails >= (ok ? 8 : 3)) done(true); };
  const timer = setTimeout(() => { if (!ok) done(true); }, 12000);
  function done(fail: boolean) { clearTimeout(timer); m.off('sourcedata', loaded); m.off('error', failed); if (fail) fallback(m); }
  m.on('sourcedata', loaded);
  m.on('error', failed);
}

async function addOutdoors(m: MlMap) {
  const st = await outdoorsStyle();
  if (!st || !Array.isArray(st.layers)) { fallback(m); return; }
  try {
    if (st.glyphs) m.setGlyphs(st.glyphs);
    if (typeof st.sprite === 'string') m.setSprite(st.sprite);
    // added straight to the style without validation, as the compare page loads it (validateStyle
    // off): Mapbox's style has properties MapLibre doesn't know, and map.addLayer would validate,
    // and serialise the whole style, once per layer
    const style = (m as unknown as { style: { addSource: Function; addLayer: Function } }).style;
    // a layer with a property MapLibre can't draw is tried again with validation, which drops just
    // that layer rather than the whole map
    const add = (l: LayerSpecification) => {
      try { style.addLayer(l, 'satellite', { validate: false }); }
      catch { if (m.getLayer(l.id)) m.removeLayer(l.id); m.addLayer(l, 'satellite'); }
    };
    for (const [id, src] of Object.entries(st.sources)) if (!m.getSource(id)) style.addSource(id, src, { validate: false });
    const sat = m.getLayoutProperty('satellite', 'visibility') === 'visible';
    vectorIds = [];
    for (const l of st.layers) {
      if (m.getLayer(l.id)) continue;
      const own = (l as { layout?: { visibility?: string } }).layout;
      if (own?.visibility === 'none') { add(l); continue; }
      add({ ...l, layout: { ...own, ...(sat ? { visibility: 'none' } : {}) } } as typeof l);
      vectorIds.push(l.id);
    }
    m.removeLayer('paper'); // also redraws with the new layers
    watchTiles(m, Object.entries(st.sources).filter(([, src]) => src.type === 'vector').map(([id]) => id));
  } catch (e) {
    console.warn('Mapbox Outdoors could not be drawn live; using the pictures', e);
    fallback(m);
  }
}

// a route drawn up to `p` (0–1) of its length
function trailGradient(p: number, color: string) {
  const at = Math.min(0.999, Math.max(0.001, p));
  return ['step', ['line-progress'], color, at, 'rgba(0, 0, 0, 0)'] as ExpressionSpecification;
}

// keep the loop clear of the panel: beside it on wide screens, above the bottom sheet on phones
function padding() {
  const panel = document.querySelector('.panel')?.getBoundingClientRect();
  if (isSheet()) return { top: 70, bottom: (panel ? innerHeight - panel.top : innerHeight * 0.5) + 16, left: 24, right: 24 };
  return { top: 70, bottom: 60, left: (panel?.right ?? 440) + 30, right: 70 };
}

// a small chevron, drawn once, for the walking direction along the picked loop
function chevron(): ImageData {
  const n = 40, c = new OffscreenCanvas(n, n), g = c.getContext('2d')!;
  g.lineCap = 'round'; g.lineJoin = 'round';
  const path = () => { g.beginPath(); g.moveTo(14, 10); g.lineTo(26, 20); g.lineTo(14, 30); };
  g.strokeStyle = '#FFFFFF'; g.lineWidth = 9; path(); g.stroke();
  g.strokeStyle = '#1E2B22'; g.lineWidth = 4.5; path(); g.stroke();
  return g.getImageData(0, 0, n, n);
}

const TILE = devicePixelRatio > 2.2 ? 320 : 384; // see the Mapbox sources in baseStyle
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

// an opened loop keeps the visitor's angle: no automatic tilt (Arwin, 24 Dec); leave room for the panel
function fitLoop(m: MlMap, loop: Loop) {
  const [w, s, e, n] = loop.bbox;
  m.fitBounds([[w, s], [e, n]], { pitch: m.getPitch(), bearing: m.getBearing(), maxZoom: 14,
    padding: padding(), duration: still() ? 0 : 1200 });
}

// Top right: a compass that only resets (north up, flat; Arwin, 24 Dec: "make it act as a reset"),
// its needle showing the bearing, and "3D", which toggles the slant opened loops used to get
const SLANT = { pitch: 52 }; // tilts only: the button never turns the map (Arwin, 24 Dec)
class SlantControl {
  private box?: HTMLDivElement;
  onAdd(m: MlMap) {
    const box = this.box = document.createElement('div');
    box.className = 'maplibregl-ctrl slant-ctrl';
    const reset = document.createElement('div');
    reset.className = 'maplibregl-ctrl-group';
    const r = document.createElement('button');
    r.type = 'button'; r.className = 'reset-btn'; r.title = 'North up, flat'; r.setAttribute('aria-label', 'Reset the view: north up, flat');
    r.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l4 9h-8z" fill="currentColor"/><path d="M12 21l-4-9h8z" fill="currentColor" opacity=".3"/></svg>';
    const needle = r.firstElementChild as SVGElement;
    const turn = () => { needle.style.transform = `rotateX(${m.getPitch()}deg) rotate(${-m.getBearing()}deg)`; };
    m.on('rotate', turn); m.on('pitch', turn); turn();
    r.addEventListener('click', () => m.easeTo({ bearing: 0, pitch: 0, duration: still() ? 0 : 600 }));
    reset.append(r);
    const group = document.createElement('div');
    group.className = 'maplibregl-ctrl-group';
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'slant-btn'; b.textContent = '3D'; b.title = '3D view (or Ctrl/⌘ + drag)';
    const sync = () => b.setAttribute('aria-pressed', String(m.getPitch() > 1));
    b.addEventListener('click', () => {
      const on = m.getPitch() > 1;
      m.easeTo({ ...(on ? { pitch: 0 } : SLANT), duration: still() ? 0 : 700 });
    });
    m.on('pitchend', sync); sync();
    group.append(b);
    box.append(reset, group);
    return box;
  }
  onRemove() { this.box?.remove(); }
}

// Ctrl + drag (Cmd + drag on a Mac, where Ctrl + click is a right click) tilts and rotates. Our own
// handler rather than MapLibre's: Arwin found its rotation the wrong way round (24 Dec), so here
// dragging right turns the map the other way. Nothing turns the map by itself.
function modDragRotates(m: MlMap) {
  m.dragRotate.disable();
  const box = m.getCanvasContainer();
  box.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse' || e.button !== 0 || !(e.ctrlKey || e.metaKey)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    let x = e.clientX, y = e.clientY;
    box.setPointerCapture(e.pointerId);
    box.style.cursor = 'grabbing';
    const move = (ev: PointerEvent) => {
      const dx = ev.clientX - x, dy = ev.clientY - y; x = ev.clientX; y = ev.clientY;
      m.jumpTo({ bearing: m.getBearing() + dx * 0.8, pitch: Math.min(70, Math.max(0, m.getPitch() - dy * 0.5)) });
    };
    const up = () => { box.removeEventListener('pointermove', move); box.removeEventListener('pointerup', up); box.removeEventListener('pointercancel', up);
      box.style.cursor = ''; m.fire('pitchend'); };
    box.addEventListener('pointermove', move); box.addEventListener('pointerup', up); box.addEventListener('pointercancel', up);
  }, { capture: true });
  // MapLibre's pan must not start under the same press
  box.addEventListener('mousedown', e => { if (e.button === 0 && (e.ctrlKey || e.metaKey)) e.stopImmediatePropagation(); }, { capture: true });
}

const empty = { type: 'FeatureCollection' as const, features: [] };

interface Props {
  areas: Area[];
  loops: Loop[];
  selected: Loop | null;
  detail: LoopDetail | null;
  hovered: string | null;
  me: LngLat | null;
  focus: { bounds: [LngLat, LngLat]; key: number } | null;
  sheet: Sheet;
  onSelect: (id: string) => void;
  onHover: (id: string | null) => void;
  onView: (b: [number, number, number, number], zoom: number) => void;
  /** the exact start for new loops, and how it moves (a tap or a drag); none outside that step */
  pin?: LngLat | null;
  /** "Show where it works": the regions where hikes can be generated, as named, tappable boxes */
  regionPick?: { label: string; box: [LngLat, LngLat]; go: () => void }[] | null;
  onPin?: (p: LngLat) => void;
  layer?: Layer;
  steep?: boolean;
  /** bumped to bring the opened loop back into view and ping its start */
  ping?: number;
  /** while loops are being made: the ones found so far, drawn as trails, and where the search is */
  trails?: LngLat[][] | null;
  seeking?: LngLat | null;
}

export default function MapView({ areas, loops, selected, detail, hovered, me, focus, sheet, onSelect, onHover, onView, pin, onPin, layer = 'map', steep = false, ping = 0, trails = null, seeking = null, regionPick = null }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MlMap | null>(null);
  const ready = useRef(false);
  const queue = useRef<((m: MlMap) => void)[]>([]);
  const handlers = useRef({ onSelect, onHover, onView, onPin });
  handlers.current = { onSelect, onHover, onView, onPin };

  useEffect(() => {
    const map = new MlMap({
      container: box.current!, style: baseStyle(), attributionControl: { compact: true }, transformRequest: fromMapbox, validateStyle: false,
      bounds: nearestArea(areas)?.bounds ?? [[-1, 51], [0.5, 52]],
      fitBoundsOptions: { padding: isSheet() ? { top: 60, bottom: innerHeight * 0.5, left: 20, right: 20 } : { top: 60, bottom: 40, left: 470, right: 40 } }, maxPitch: 70, dragRotate: true,
    });
    mapRef.current = map;
    (window as unknown as { __tfMap?: MlMap }).__tfMap = map; // read by scripts/site_check.js
    // no zoom buttons: scroll, double-click and pinch already zoom
    map.addControl(new SlantControl(), 'top-right');
    if (__MAPBOX_TOKEN__) map.addControl({
      // a picture, not a link: the credits beside it already link to Mapbox
      onAdd: () => { const d = document.createElement('div'); d.className = 'maplibregl-ctrl mapbox-logo'; d.setAttribute('role', 'img'); d.setAttribute('aria-label', 'Mapbox'); return d; },
      onRemove: () => {},
    }, 'bottom-right');
    modDragRotates(map);
    map.on('load', () => {
      if (__MAPBOX_TOKEN__) addOutdoors(map);
      map.addSource('loops', { type: 'geojson', data: empty, promoteId: 'id' });
      map.addSource('starts', { type: 'geojson', data: empty, promoteId: 'id' });
      map.addSource('picked', { type: 'geojson', data: empty });
      map.addSource('me', { type: 'geojson', data: empty });
      map.addSource('picked-start', { type: 'geojson', data: empty });
      // loops being made: earlier ones as faint trails, the newest drawing itself along its route
      map.addSource('trail-old', { type: 'geojson', data: empty });
      map.addSource('trail-new', { type: 'geojson', data: empty, lineMetrics: true });
      map.addLayer({ id: 'trail-old', type: 'line', source: 'trail-old', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#1E2B22', 'line-width': 2.5, 'line-opacity': 0.35 } });
      map.addLayer({ id: 'trail-new-case', type: 'line', source: 'trail-new', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#FFFFFF', 'line-width': 7, 'line-gradient': trailGradient(0, '#FFFFFF') } });
      map.addLayer({ id: 'trail-new', type: 'line', source: 'trail-new', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#A65F12', 'line-width': 3.5, 'line-gradient': trailGradient(0, '#A65F12') } });
      map.addLayer({ id: 'loops-case', type: 'line', source: 'loops', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#FFFFFF', 'line-opacity': ['case', ['boolean', ['feature-state', 'open'], false], 0, 0.85], 'line-width': ['interpolate', ['linear'], ['zoom'], 7, 2.5, 13, 6] } });
      map.addLayer({ id: 'loops', type: 'line', source: 'loops', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': ['case', ['boolean', ['feature-state', 'hover'], false], '#A65F12', '#1E2B22'],
          'line-width': ['interpolate', ['linear'], ['zoom'], 7, 1.2, 13, 3],
          // the opened loop is drawn by 'picked' from its full line; its simplified copy here would
          // show as a second line cutting the corners (Arwin, 25 Dec)
          'line-opacity': ['case', ['boolean', ['feature-state', 'open'], false], 0, ['boolean', ['feature-state', 'dim'], false], 0.25, 0.9] } });
      map.addLayer({ id: 'picked-case', type: 'line', source: 'picked', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#FFFFFF', 'line-width': 9 } });
      map.addLayer({ id: 'picked', type: 'line', source: 'picked', layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: { 'line-color': '#E9A23B', 'line-width': 5 } });
      map.addImage('chevron', chevron(), { pixelRatio: 2 });
      map.addLayer({ id: 'picked-dir', type: 'symbol', source: 'picked', layout: {
        'symbol-placement': 'line', 'symbol-spacing': 110, 'icon-image': 'chevron', 'icon-size': ['interpolate', ['linear'], ['zoom'], 10, 0.9, 14, 1.25],
        'icon-rotation-alignment': 'map', 'icon-pitch-alignment': 'map', 'icon-allow-overlap': true, 'icon-ignore-placement': true } });
      map.addLayer({ id: 'starts', type: 'circle', source: 'starts', paint: {
        'circle-radius': ['case', ['boolean', ['feature-state', 'hover'], false], 9, 7],
        'circle-color': '#E9A23B', 'circle-stroke-color': '#1E2B22', 'circle-stroke-width': 2.5 } });
      // where new loops can be made on the device: the published network tiles, lightly shaded
      map.addSource('coverage', { type: 'geojson', data: empty });
      // shown zoomed out only: close in, the whole view would be tinted
      map.addLayer({ id: 'coverage', type: 'fill', source: 'coverage', maxzoom: 10,
        paint: { 'fill-color': '#E8A33D', 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 5, 0.3, 8, 0.2, 10, 0], 'fill-antialias': false } }, 'loops-case');
      coverageReady.then(() => (map.getSource('coverage') as GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection',
        features: offeredBoxes().flat().map(([w0, s0, w1, s1]) => ({ type: 'Feature' as const, properties: {},
          geometry: { type: 'Polygon' as const, coordinates: [[[w0, s0], [w1, s0], [w1, s1], [w0, s1], [w0, s0]]] } })) }));
      map.addSource('regions', { type: 'geojson', data: empty });
      map.addLayer({ id: 'regions-fill', type: 'fill', source: 'regions', paint: { 'fill-color': '#E8A33D', 'fill-opacity': 0.22 } });
      map.addLayer({ id: 'regions-line', type: 'line', source: 'regions', paint: { 'line-color': '#1E2B22', 'line-width': 2, 'line-dasharray': [2, 1.5] } });
      // the picked loop's start: a big ring, so it reads as "begin here" among the other starts
      map.addLayer({ id: 'picked-start', type: 'circle', source: 'picked-start', paint: {
        'circle-radius': 12, 'circle-color': '#FFFFFF', 'circle-stroke-color': '#1E2B22', 'circle-stroke-width': 4 } });
      map.addLayer({ id: 'me', type: 'circle', source: 'me', paint: {
        'circle-radius': 8, 'circle-color': '#2E6F95', 'circle-stroke-color': '#FFFFFF', 'circle-stroke-width': 3 } });
      ready.current = true;
      queue.current.splice(0).forEach(fn => fn(map));
    });
    let hoverId: string | null = null;
    const setHover = (id: string | null) => {
      if (id === hoverId) return;
      hoverId = id;
      map.getCanvas().style.cursor = id ? 'pointer' : '';
      handlers.current.onHover(id);
    };
    // a generous hit box, so a thin line or a small dot is easy to tap
    const hit = (p: Point) => {
      const r = matchMedia('(pointer: coarse)').matches ? 18 : 8;
      const f = map.queryRenderedFeatures([[p.x - r, p.y - r], [p.x + r, p.y + r]], { layers: ['starts', 'loops'] });
      return (f[0]?.properties?.id as string | undefined) ?? null;
    };
    map.on('mousemove', e => { if (ready.current) setHover(hit(e.point)); });
    map.on('mouseout', () => setHover(null));
    // the list follows the visible map: report its bounds once it settles
    // (only the part not covered by the panel, which is what the visitor can see)
    const report = () => {
      const c = map.getContainer(), p = document.querySelector('.panel')?.getBoundingClientRect();
      let [x0, y0, x1, y1] = [0, 0, c.clientWidth, c.clientHeight];
      if (p && isSheet()) y1 = Math.max(80, Math.min(y1, p.top));
      else if (p) x0 = Math.min(x1 - 80, p.right);
      const pts = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([x, y]) => map.unproject([x, y]));
      handlers.current.onView([Math.min(...pts.map(q => q.lng)), Math.min(...pts.map(q => q.lat)),
        Math.max(...pts.map(q => q.lng)), Math.max(...pts.map(q => q.lat))], map.getZoom());
    };
    map.on('moveend', report);
    map.once('load', report);
    map.on('click', e => {
      // while an exact start is being set, a tap moves the pin instead of opening a loop
      if (handlers.current.onPin) { handlers.current.onPin([e.lngLat.lng, e.lngLat.lat]); return; }
      const id = ready.current && hit(e.point); if (id) handlers.current.onSelect(id);
    });
    return () => { map.remove(); mapRef.current = null; ready.current = false; };
  }, []);

  // data layers follow the props; each effect waits for the style to load once
  const whenReady = (fn: (m: MlMap) => void) => {
    const m = mapRef.current;
    if (!m) return;
    if (ready.current) fn(m); else queue.current.push(fn);
  };

  useEffect(() => whenReady(m => {
    (m.getSource('loops') as GeoJSONSource).setData({ type: 'FeatureCollection', features: loops.map(l => ({
      type: 'Feature', properties: { id: l.id }, geometry: { type: 'LineString', coordinates: l.line } })) });
    (m.getSource('starts') as GeoJSONSource).setData({ type: 'FeatureCollection', features: loops.map(l => ({
      type: 'Feature', properties: { id: l.id }, geometry: { type: 'Point', coordinates: l.start } })) });
  }), [loops]);

  useEffect(() => whenReady(m => {
    // other loops step back for an opened one, and while new ones are being made
    loops.forEach(l => m.setFeatureState({ source: 'loops', id: l.id }, { dim: (!!selected && l.id !== selected.id) || !!seeking, open: l.id === selected?.id }));
    const line = detail?.line ?? selected?.line;
    (m.getSource('picked') as GeoJSONSource).setData(line && selected
      ? { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: line } } : empty);
    (m.getSource('picked-start') as GeoJSONSource).setData(selected
      ? { type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: selected.start } } : empty);
    // 3D terrain only for an opened loop: draped over terrain, the map's tiles render softer, so
    // browsing stays flat and sharp (Arwin, 23 Dec: "a little low dpi")
    const want = !!selected;
    if (want !== !!m.getTerrain()) m.setTerrain(want ? { source: 'dem', exaggeration: 1.8 } /* was 1.35: low hills like Groesbeek read as flat (Arwin, 23 Dec) */ : null);
    if (selected) fitLoop(m, selected);
    else if (m.getPitch() > 0) m.easeTo({ pitch: 0, bearing: 0, duration: 600 });
  }), [selected, detail, loops, !!seeking]);

  // on a phone, moving the sheet gives the loop the whole screen; refit once it has moved
  const firstSheet = useRef(true);
  useEffect(() => {
    if (firstSheet.current) { firstSheet.current = false; return; }
    if (sheet === 'full') return; // the list covers the map; refit when it comes down
    const t = setTimeout(() => whenReady(m => { if (selected) fitLoop(m, selected); }), 380);
    return () => clearTimeout(t);
  }, [sheet]); // eslint-disable-line react-hooks/exhaustive-deps

  // hover comes from the map or the list; one state, drawn on both the line and its start
  const shown = useRef<string | null>(null);
  useEffect(() => whenReady(m => {
    for (const source of ['loops', 'starts']) {
      if (shown.current) m.setFeatureState({ source, id: shown.current }, { hover: false });
      if (hovered) m.setFeatureState({ source, id: hovered }, { hover: true });
    }
    shown.current = hovered;
  }), [hovered]);

  useEffect(() => whenReady(m => {
    (m.getSource('me') as GeoJSONSource).setData(me ? { type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: me } } : empty);
  }), [me]);

  // the regions where hikes can be generated: an outline each and a name to tap. Names that would
  // overlap at this zoom merge into one "N regions" tag that zooms in on them, so each stays readable
  // and tappable at world zoom
  const regionMarks = useRef<Marker[]>([]);
  const regionPlace = useRef<(() => void) | null>(null);
  useEffect(() => whenReady(m => {
    const boxes = (regionPick ?? []).map(r => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'Polygon' as const,
      coordinates: [[[r.box[0][0], r.box[0][1]], [r.box[1][0], r.box[0][1]], [r.box[1][0], r.box[1][1]], [r.box[0][0], r.box[1][1]], [r.box[0][0], r.box[0][1]]]] } }));
    (m.getSource('regions') as GeoJSONSource).setData({ type: 'FeatureCollection', features: boxes });
    const place = () => {
      regionMarks.current.splice(0).forEach(mk => mk.remove());
      if (!regionPick?.length) return;
      type Group = { at: LngLat; x: number; y: number; w: number; items: typeof regionPick };
      const groups: Group[] = [];
      for (const r of regionPick) {
        const at: LngLat = [(r.box[0][0] + r.box[1][0]) / 2, (r.box[0][1] + r.box[1][1]) / 2];
        const pt = m.project(at), w = 30 + 8 * r.label.length;
        const g = groups.find(g => Math.abs(g.x - pt.x) < (g.w + w) / 2 + 8 && Math.abs(g.y - pt.y) < 52);
        if (g) { g.items.push(r); g.w = Math.max(g.w, 110); }
        else groups.push({ at, x: pt.x, y: pt.y, w, items: [r] });
      }
      for (const g of groups) {
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'region-tag';
        b.textContent = g.items.length === 1 ? g.items[0].label : `${g.items.length} regions`;
        if (g.items.length > 1) b.setAttribute('aria-label', `${g.items.length} regions: ${g.items.map(r => r.label).join(', ')}. Zoom in`);
        b.addEventListener('click', e => {
          e.stopPropagation();
          if (g.items.length === 1) { g.items[0].go(); return; }
          m.fitBounds(boxAround(g.items.flatMap(r => r.box)), { padding: padding(), duration: still() ? 0 : 900 });
        });
        regionMarks.current.push(new Marker({ element: b }).setLngLat(g.at).addTo(m));
      }
    };
    if (regionPlace.current) m.off('zoomend', regionPlace.current);
    regionPlace.current = regionPick?.length ? place : null;
    place();
    if (regionPick?.length) m.on('zoomend', place);
  }), [regionPick]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { regionMarks.current.splice(0).forEach(mk => mk.remove()); }, []);

  // wait for the sheet to settle first: the padding is measured from it, and a full sheet leaves no room
  useEffect(() => {
    if (!focus) return;
    const t = setTimeout(() => whenReady(m => m.fitBounds(focus.bounds, { pitch: 0, bearing: 0, maxZoom: 11, padding: padding(),
      duration: still() ? 0 : 1200 })), isSheet() ? 380 : 0);
    return () => clearTimeout(t);
  }, [focus]); // eslint-disable-line react-hooks/exhaustive-deps

  // map, satellite or steepness; on dark imagery the loops turn white with a dark edge
  useEffect(() => whenReady(m => {
    const sat = layer === 'satellite' && !!m.getLayer('satellite');
    if (m.getLayer('satellite')) m.setLayoutProperty('satellite', 'visibility', sat ? 'visible' : 'none');
    // the map underneath is hidden under imagery, so only the imagery's credits show
    for (const id of vectorIds) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', sat ? 'none' : 'visible');
    if (rasterFallback) for (const id of ['relief', 'mapbox']) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', sat ? 'none' : 'visible');
    m.setLayoutProperty('slope', 'visibility', steep ? 'visible' : 'none');
    m.setLayoutProperty('shade', 'visibility', sat ? 'none' : 'visible');
    m.setPaintProperty('loops-case', 'line-color', sat ? '#1E2B22' : '#FFFFFF');
    m.setPaintProperty('loops', 'line-color', sat ? ['case', ['boolean', ['feature-state', 'hover'], false], '#E9A23B', '#FFFFFF']
      : ['case', ['boolean', ['feature-state', 'hover'], false], '#A65F12', '#1E2B22']);
  }), [layer, steep]);

  // each loop the search keeps draws itself along its route, then steps back as a faint trail
  const drawn = useRef(0);
  const drawing = useRef(0);
  useEffect(() => whenReady(m => {
    const lines = trails ?? [];
    const old = lines.length > 1 ? lines.slice(0, -1) : [];
    const fc = (ls: LngLat[][]) => ({ type: 'FeatureCollection' as const, features: ls.map(c => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'LineString' as const, coordinates: c } })) });
    (m.getSource('trail-old') as GeoJSONSource).setData(fc(old));
    (m.getSource('trail-new') as GeoJSONSource).setData(fc(lines.slice(-1)));
    if (lines.length <= drawn.current) { drawn.current = lines.length; return; }
    drawn.current = lines.length;
    const t0 = performance.now(), ms = 1400;
    // one drawing at a time: a newer loop takes over from one still being drawn
    cancelAnimationFrame(drawing.current);
    const step = (t: number) => {
      const p = still() ? 1 : Math.min(1, (t - t0) / ms), e = 1 - (1 - p) ** 3;
      m.setPaintProperty('trail-new', 'line-gradient', trailGradient(e, '#A65F12'));
      m.setPaintProperty('trail-new-case', 'line-gradient', trailGradient(e, '#FFFFFF'));
      if (p < 1) drawing.current = requestAnimationFrame(step);
    };
    drawing.current = requestAnimationFrame(step);
  }), [trails?.length]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => cancelAnimationFrame(drawing.current), []);

  // where the search is looking: a soft pulse at the start (still when motion is reduced)
  const seek = useRef<Marker | null>(null);
  useEffect(() => {
    const m = mapRef.current;
    if (!m) return;
    if (!seeking) { seek.current?.remove(); seek.current = null; return; }
    if (!seek.current) {
      const el = document.createElement('div');
      el.className = 'seek';
      el.append(document.createElement('i'), document.createElement('i'));
      seek.current = new Marker({ element: el }).setLngLat(seeking).addTo(m);
    } else seek.current.setLngLat(seeking);
  }, [seeking?.[0], seeking?.[1]]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!ping || !selected) return;
    whenReady(m => {
      fitLoop(m, selected);
      if (still()) return;
      const el = document.createElement('div');
      el.className = 'ping';
      const mk = new Marker({ element: el }).setLngLat(selected.start).addTo(m);
      setTimeout(() => mk.remove(), 2200);
    });
  }, [ping]); // eslint-disable-line react-hooks/exhaustive-deps

  const marker = useRef<Marker | null>(null);
  useEffect(() => {
    const m = mapRef.current;
    if (!m) return;
    if (!pin) { marker.current?.remove(); marker.current = null; return; }
    if (!marker.current) {
      const el = document.createElement('div');
      el.className = 'pin'; // the marker sets its own transform on this element, so the drop shape is a child
      el.appendChild(document.createElement('i'));
      el.setAttribute('aria-label', 'Start point');
      marker.current = new Marker({ element: el, anchor: 'bottom', draggable: true }).setLngLat(pin).addTo(m);
      marker.current.on('dragend', () => { const p = marker.current!.getLngLat(); handlers.current.onPin?.([p.lng, p.lat]); });
    } else marker.current.setLngLat(pin);
    marker.current.setDraggable(!!onPin);
  }, [pin, onPin]);

  return <div ref={box} className="map" role="region" aria-label="Map of hilly loops" />;
}
