"""GPX files and an overview map page."""
import base64
import json
import os
import re
from xml.sax.saxutils import escape


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def write_gpx(path, name, desc, lat, lon, ele):
    pts = "\n".join(
        f'      <trkpt lat="{a:.6f}" lon="{b:.6f}"><ele>{z:.1f}</ele></trkpt>'
        for a, b, z in zip(lat, lon, ele))
    path.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="hillhike" xmlns="http://www.topografix.com/GPX/1/1">
  <metadata><name>{escape(name)}</name><desc>{escape(desc)}</desc></metadata>
  <trk>
    <name>{escape(name)}</name>
    <desc>{escape(desc)}</desc>
    <trkseg>
{pts}
    </trkseg>
  </trk>
</gpx>
""")


def font_css():
    """@font-face rules for the bundled Klima webfonts, embedded as base64 so the page stays one
    file. The files are shipped unmodified (CC BY-NC-ND 4.0, see static/fonts/LICENCE-Klima.md)."""
    from pathlib import Path as _P
    rules = []
    for weight, name in ((400, "regular"), (700, "bold")):
        data = base64.b64encode((_P(__file__).parent / "static" / "fonts" / f"klima-{name}-web.woff2").read_bytes()).decode()
        rules.append(f'@font-face{{font-family:Klima;font-style:normal;font-weight:{weight};font-display:swap;'
                     f'src:url(data:font/woff2;base64,{data}) format("woff2")}}')
    return "".join(rules)


def write_index(path, routes, meta=None):
    meta = meta or {"title": "Hilly loops", "subtitle": ""}
    from pathlib import Path as _P
    css = (_P(__file__).parent / "static" / "leaflet.css").read_text()
    font = font_css()
    # the route data goes in its own script file: it can be megabytes for a catalogue,
    # and a <script src> loads from disk too, where fetch() would be blocked
    (path.parent / "routes.js").write_text("window.HH_ROUTES=" + json.dumps(routes, separators=(",", ":")) + ";\n")
    # read at build time so the token is never stored in the repository; a public (pk.) token
    # ships in the page anyway, a secret one must never end up there
    token = os.environ.get("HILLHIKE_MAPBOX_TOKEN", "").strip()
    if token and not re.fullmatch(r"pk\.[A-Za-z0-9._-]+", token):
        raise ValueError("HILLHIKE_MAPBOX_TOKEN must be a public token (pk.…), not a secret one")
    html = (INDEX_HTML.replace("__LEAFLET_CSS__", css).replace("__FONT_CSS__", font)
            .replace("__RELIEF_TEXT__", escape(meta.get("relief_source", "AHN and NRW")))
            .replace("__RELIEF__", escape("Relief: " + meta.get("relief_source", "AHN, Geobasis NRW")))
            .replace("__MAPBOX_TOKEN__", json.dumps(token))
            .replace("__TITLE__", escape(meta["title"])).replace("__SUBTITLE__", escape(meta["subtitle"])))
    path.write_text(html)
    (path.parent / "leaflet.js").write_text((_P(__file__).parent / "static" / "leaflet.js").read_text())


def _inline_js(text):
    # keep a script's text from closing its own <script> element
    return re.sub(r"</(script)", r"<\\/\1", text, flags=re.I)


def bundle_index(path):
    """Make index.html one self-contained file, so it opens from a phone's file viewer or a
    mail attachment, where sibling <script src> and image files are not loaded."""
    d = path.parent
    html = path.read_text()
    payload = {}
    for p in sorted((d / "basemap").glob("*.js")) + sorted((d / "gpx").glob("*.js")):
        payload[p.relative_to(d).as_posix()] = p.read_text()
    for p in sorted((d / "basemap").glob("*.jpg")):
        payload[p.relative_to(d).as_posix()] = "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()
    bundle = "<script>window.HH_BUNDLE=" + _inline_js(json.dumps(payload, separators=(",", ":"))) + ";</script>\n"
    for name in ("leaflet.js", "basemap/areas.js", "routes.js"):
        tag = f'<script src="{name}"></script>'
        assert html.count(tag) == 1, name
        body = _inline_js((d / name).read_text())
        html = html.replace(tag, ("" if name != "leaflet.js" else bundle) + f"<script>\n{body}\n</script>")
    path.write_text(html)


INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>__LEAFLET_CSS__</style>
<style>__FONT_CSS__</style>
<style>
/* Too Flat, "Ink and sun": ground #F7F8FA, surfaces white, ink #1E2B22, sun #E9A23B used for
   decoration and fills; sun ink #A65F12 carries text accents (4.9:1 on white). Type: Klima
   (the family the design calls Clima), with the system sans as fallback. Cards 10px, buttons and chips 20px.
   Single file, phone first. */
:root{--bg:#F7F8FA;--surface:#FFFFFF;--subtle:#EEF0F2;--line:#DFE2E6;--edge:#C8CCD2;--ink:#1E2B22;--ink2:#44484F;
  --mute:#5E6268;--sun:#E9A23B;--sunink:#A65F12;--suntint:#FCEFD9;--acc:#A65F12;color-scheme:light}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/21px Klima,system-ui,-apple-system,"Segoe UI",sans-serif;
  display:grid;grid-template-columns:minmax(0,390px) minmax(0,1fr);height:100dvh}
#side{overflow:auto;border-right:1px solid var(--line);background:var(--surface)}
.brand{display:flex;align-items:center;gap:10px;height:64px;padding:0 16px;border-bottom:1px solid var(--line);
  font-size:20px;font-weight:700;letter-spacing:-.01em;color:var(--ink);text-decoration:none}
.brand svg{flex:none}
header{padding:16px 16px 12px}
h1{font-size:28px;line-height:34px;font-weight:700;letter-spacing:-.015em;margin:0 0 6px}
header p{margin:0;color:var(--mute);font-size:14px;line-height:19px}
#map{height:100%;background:#E6E9EE}
.sort{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:0 16px 14px;font-size:13px;color:var(--mute)}
.sort button{font:inherit;font-size:14px;color:var(--ink);background:var(--surface);border:1px solid var(--edge);border-radius:20px;padding:6px 14px;min-height:40px;cursor:pointer}
.sort button[aria-pressed=true]{background:var(--ink);color:#FFFFFF;border-color:var(--ink)}
.sort .dir{min-width:40px;padding:6px 0}
.fbox{padding:0 16px 4px}
.fbox summary{cursor:pointer;font-weight:700;font-size:15px;padding:6px 0 10px;min-height:40px}
.flt{display:grid;gap:10px;padding:0 0 14px;font-size:13px;line-height:16px;color:var(--mute)}
.flt label{display:grid;gap:4px}
.flt output{color:var(--ink);font-weight:700;font-variant-numeric:tabular-nums}
.flt input[type=range]{width:100%;accent-color:var(--sun);min-height:32px}
.flt .two{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.areas{display:flex;flex-wrap:wrap;gap:6px}
.areas button{font:inherit;font-size:13px;color:var(--ink);background:var(--surface);border:1px solid var(--edge);border-radius:20px;padding:4px 12px;min-height:34px;cursor:pointer}
.areas button[aria-pressed=true]{background:var(--suntint);border-color:var(--sun)}
.frow{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.frow span{flex:1;color:var(--ink);font-weight:600}
.frow button{font:inherit;font-size:14px;padding:8px 14px;min-height:40px;border-radius:20px;border:1px solid var(--edge);background:var(--surface);color:var(--ink);cursor:pointer}
.r[hidden]{display:none}
.r{padding:14px 16px;border-top:1px solid var(--line);cursor:pointer;display:grid;grid-template-columns:32px minmax(0,1fr);gap:0 10px}
.r:hover{background:var(--subtle)}
.r.on{background:var(--suntint)}
.r:focus-visible{outline:3px solid var(--sun);outline-offset:-3px}
.n{font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums;font-size:17px;line-height:24px}
.r b{display:block;font-size:19px;line-height:24px;font-weight:700;letter-spacing:-.005em}
.stats{margin:8px 0 4px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.stats div{padding:8px 0 8px 8px;border-right:1px solid var(--line)}
.stats div:first-child{padding-left:0}
.stats div:last-child{border-right:0}
.stats dt{font-size:12px;line-height:16px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--ink2)}
.stats dd{margin:2px 0 0;font-size:16px;line-height:20px;font-weight:700;font-variant-numeric:tabular-nums}
.st{color:var(--mute);font-size:13px;line-height:18px}
.st span{white-space:nowrap}
.acts{display:none;gap:10px;align-items:center;flex-wrap:wrap;margin-top:8px;font-size:14px}
.r.on .acts{display:flex}
.acts a{color:var(--ink);font-weight:600}
.acts button{font:inherit;font-size:14px;padding:8px 14px;min-height:40px;border-radius:20px;border:1px solid var(--edge);background:var(--surface);color:var(--ink);cursor:pointer}
.prof{display:none;width:100%;height:56px;margin-top:8px}
.r.on .prof{display:block}
.prof path{fill:#F3D9A8;stroke:var(--sunink);stroke-width:1.2}
.place{font:600 12px/1 Klima,system-ui,sans-serif;color:var(--ink2);text-shadow:0 0 3px #fff,0 0 3px #fff;white-space:nowrap}
.place.v{font-size:13px}
.pin{display:grid;place-items:center;width:26px;height:26px;border-radius:50%;color:#fff;font:700 12px/1 Klima,system-ui,sans-serif;border:2px solid #fff;box-shadow:0 1px 3px #0006;cursor:pointer}
.pin.on{transform:scale(1.25)}
.hh-tip{font-size:13px}
.pick-list{display:grid;gap:4px;min-width:210px}
.pick-list button{all:unset;cursor:pointer;padding:6px 8px;border-radius:10px;display:flex;gap:8px;align-items:center;font-size:13px}
.pick-list button:hover,.pick-list button:focus-visible{background:var(--subtle)}
.pick-list i{width:12px;height:12px;border-radius:50%;flex:none}
.leaflet-container.hh-hit{cursor:pointer}
.leaflet-container{font:inherit}
.leaflet-control-attribution{font-size:10px!important;line-height:13px!important;max-width:64%;background:rgba(255,255,255,.75)!important;padding:1px 4px}
.hh-attr-btn{display:none;position:absolute;left:8px;bottom:8px;z-index:1000;width:30px;height:30px;border-radius:50%;
  border:1px solid var(--edge);background:var(--surface);color:var(--ink);font:700 15px/1 Georgia,serif;cursor:pointer;box-shadow:0 1px 3px #0003}
.hh-attr-btn:focus-visible{outline:3px solid var(--sun);outline-offset:2px}
@media (max-width:600px){.leaflet-control-attribution{max-width:70%}
  .hh-attr-btn{display:block}
  .hh-attr-closed .leaflet-control-attribution{font-size:0!important;line-height:0!important;padding:0!important;background:none!important}}
.leaflet-control-layers-toggle{background-image:none!important;width:auto!important;height:auto!important;padding:8px 12px;font-size:13px;color:var(--ink);text-decoration:none}
.leaflet-control-layers-toggle::after{content:"Background"}
@media(max-width:700px){body{grid-template-columns:1fr;grid-template-rows:48dvh minmax(0,1fr)}#map{grid-row:1}#side{grid-row:2;border:0}}
</style></head><body>
<div id="side"><a class="brand" href="../" aria-label="Too Flat home"><svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true"><path d="M2 22 L10 10 L15 17 L19 12 L26 22 Z" fill="#1E2B22"></path><circle cx="21" cy="7" r="3" fill="#E9A23B"></circle></svg>Too Flat</a><header><h1>__TITLE__</h1>
<p>__SUBTITLE__
Background: relief from __RELIEF_TEXT__ elevation data, land cover and paths from OpenStreetMap
(brown dashes unpaved, grey paved). Paths appear when you zoom in.</p></header>
<details class="fbox" open><summary>Filters</summary>
<form class="flt" id="flt" onsubmit="return false">
  <label>Length <output id="o-len"></output>
    <span class="two"><input type="range" id="f-kmin" step="1" aria-label="Minimum length (km)"><input type="range" id="f-kmax" step="1" aria-label="Maximum length (km)"></span></label>
  <label>Paved at most <output id="o-pav"></output><input type="range" id="f-pav" step="1"></label>
  <label>Climbing at least <output id="o-gain"></output><input type="range" id="f-gain" step="25"></label>
  <label>Climbing per km at least <output id="o-gpk"></output><input type="range" id="f-gpk" step="1"></label>
  <div class="areas" id="f-areas" role="group" aria-label="Areas"></div>
  <div class="frow"><span id="o-count"></span><button type="button" id="f-zoom">Zoom to results</button><button type="button" id="f-reset">Reset</button></div>
</form></details>
<div class="sort" role="group" aria-label="Sort routes">
  <span>Sort by</span>
  <button type="button" data-k="gain_per_km" aria-pressed="true">Climbing per km</button>
  <button type="button" data-k="gain" aria-pressed="false">Climbing</button>
  <button type="button" data-k="km" aria-pressed="false">Distance</button>
  <button type="button" class="dir" aria-label="Reverse order" title="Reverse order">↓</button>
</div>
<div id="list"></div></div><div id="map"></div>
<script src="leaflet.js"></script>
<script src="basemap/areas.js"></script>
<script src="routes.js"></script>
<script>
{
const routes = window.HH_ROUTES || [];
const esc = t => String(t).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const local = location.protocol === 'file:';
// files load beside the page, or from the inlined bundle when the page is a single file (bundle_index)
const bundled = window.HH_BUNDLE || {};
const asset = p => bundled[p] || p;
const loadJs = p => { const s = document.createElement('script');
  if (bundled[p]) s.textContent = bundled[p]; else s.src = p; document.head.appendChild(s); };
const map = L.map('map', { preferCanvas: true, zoomSnap: 0.5 });
map.attributionControl.addAttribution('Klima © M. Hinders-Anderson, CC BY-NC-ND 4.0');
const canvas = L.canvas({ padding: 0.3 });

// ---- background layers ----
const builtIn = L.layerGroup();
const areas = window.HH_AREAS || {};
const loaded = {}, pathLayers = L.layerGroup(), placeLayers = L.layerGroup();
for (const [k, b] of Object.entries(areas)) {
  L.imageOverlay(asset(`basemap/${k}.jpg`), b, { opacity: 1, interactive: false }).addTo(builtIn);
}
const attrib = '__RELIEF__ · Map data © OpenStreetMap contributors';
builtIn.getAttribution = () => attrib;
const topo = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
  { maxZoom: 17, subdomains: 'abc', attribution: '© OpenTopoMap (CC-BY-SA), © OpenStreetMap contributors' });
const osm = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors' });
// Mapbox covers the whole map, so it is the default when a token was set at build time;
// the built-in relief only covers the hike areas and stays the fallback (offline, or tiles blocked)
const mbToken = __MAPBOX_TOKEN__;
const mapbox = mbToken ? L.tileLayer(`https://api.mapbox.com/styles/v1/mapbox/outdoors-v12/tiles/256/{z}/{x}/{y}?access_token=${mbToken}`,
  { tileSize: 256, maxZoom: 18, attribution: '© Mapbox © OpenStreetMap contributors' }) : null;
const showOverlays = () => { const on = map.hasLayer(builtIn); [pathLayers, placeLayers].forEach(l => on ? l.addTo(map) : map.removeLayer(l)); };
if (mapbox) {
  let mbOk = 0, mbErr = 0;
  mapbox.on('tileload', () => mbOk++);
  mapbox.on('tileerror', () => {
    if (!mbOk && ++mbErr >= 3 && map.hasLayer(mapbox)) { map.removeLayer(mapbox); builtIn.addTo(map); showOverlays(); }
  });
}
(mapbox || builtIn).addTo(map); pathLayers.addTo(map); placeLayers.addTo(map); showOverlays();
const bases = {};
if (mapbox) bases['Mapbox outdoors'] = mapbox;
Object.assign(bases, { 'Relief map (built in)': builtIn, 'OpenTopoMap (online)': topo, 'OpenStreetMap (online)': osm });
L.control.layers(bases, null, { collapsed: true }).addTo(map);
map.attributionControl.addAttribution(attrib);
// on phones the credits fold behind an info button; on wider screens the class has no effect
const attrBtn = document.createElement('button');
attrBtn.type = 'button'; attrBtn.className = 'hh-attr-btn'; attrBtn.textContent = 'i';
attrBtn.setAttribute('aria-label', 'Map credits');
const setAttrOpen = open => {
  map.getContainer().classList.toggle('hh-attr-closed', !open);
  attrBtn.setAttribute('aria-expanded', String(open));
};
attrBtn.addEventListener('click', e => { e.stopPropagation(); setAttrOpen(map.getContainer().classList.contains('hh-attr-closed')); });
map.getContainer().appendChild(attrBtn);
setAttrOpen(false);
map.on('baselayerchange', showOverlays);

window.HH_AREA = d => {
  const u = L.layerGroup(), g = [];
  const lines = (arr, style) => arr.map(a => {
    const ll = []; for (let i = 0; i < a.length; i += 2) ll.push([a[i], a[i + 1]]);
    return L.polyline(ll, { renderer: canvas, interactive: false, ...style });
  });
  lines(d.paths.p, { color: '#8a8a8a', weight: 1.4, opacity: .8 }).forEach(l => l.addTo(u));
  lines(d.paths.u, { color: '#8a5a2b', weight: 1.4, opacity: .9, dashArray: '4 3' }).forEach(l => l.addTo(u));
  const pl = L.layerGroup();
  d.places.forEach(([name, la, lo, kind]) => L.marker([la, lo], { interactive: false, keyboard: false,
    icon: L.divIcon({ className: 'place' + (kind === 'village' || kind === 'town' ? ' v' : ''),
      html: esc(name), iconSize: null }) }).addTo(pl));
  loaded[d.key] = { paths: u, places: pl };
  refresh();
};
function inView(b) { return map.getBounds().intersects(L.latLngBounds(b)); }
function refresh() {
  const z = map.getZoom();
  for (const [k, b] of Object.entries(areas)) {
    const want = inView(b);
    if (want && z >= 12 && !loaded[k]) {
      loaded[k] = 'loading';
      loadJs(`basemap/${k}.js`);
      continue;
    }
    const L2 = loaded[k];
    if (!L2 || L2 === 'loading') continue;
    const showPaths = want && z >= 12.5, showPlaces = want && z >= 11.5;
    showPaths ? pathLayers.addLayer(L2.paths) : pathLayers.removeLayer(L2.paths);
    showPlaces ? placeLayers.addLayer(L2.places) : placeLayers.removeLayer(L2.places);
  }
}
map.on('moveend zoomend', refresh);

// ---- downloads (published page only; .gpx is not an allowed type, so wrap it in a zip) ----
const dlReady = (!local && window.claude && window.claude.use)
  ? window.claude.use('downloads').catch(() => null) : Promise.resolve(null);
const crcT = new Uint32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc32 = b => { let c = 0xFFFFFFFF; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
function zip(files) {  // minimal "stored" zip, no compression
  const enc = new TextEncoder(), parts = [], cen = []; let off = 0;
  for (const [name, text] of files) {
    const nb = enc.encode(name), db = enc.encode(text), crc = crc32(db);
    const h = new DataView(new ArrayBuffer(30));
    [[0, 0x04034b50, 4], [4, 20, 2], [14, crc, 4], [18, db.length, 4], [22, db.length, 4], [26, nb.length, 2]]
      .forEach(([o, v, n]) => n === 4 ? h.setUint32(o, v, true) : h.setUint16(o, v, true));
    parts.push(new Uint8Array(h.buffer), nb, db);
    const c = new DataView(new ArrayBuffer(46));
    [[0, 0x02014b50, 4], [4, 20, 2], [6, 20, 2], [16, crc, 4], [20, db.length, 4], [24, db.length, 4], [28, nb.length, 2], [42, off, 4]]
      .forEach(([o, v, n]) => n === 4 ? c.setUint32(o, v, true) : c.setUint16(o, v, true));
    cen.push(new Uint8Array(c.buffer), nb);
    off += 30 + nb.length + db.length;
  }
  const csize = cen.reduce((a, b) => a + b.length, 0), e = new DataView(new ArrayBuffer(22));
  [[0, 0x06054b50, 4], [8, files.length, 2], [10, files.length, 2], [12, csize, 4], [16, off, 4]]
    .forEach(([o, v, n]) => n === 4 ? e.setUint32(o, v, true) : e.setUint16(o, v, true));
  return new Blob([...parts, ...cen, new Uint8Array(e.buffer)]);
}

// ---- routes ----
const colors = ['#A65F12','#1E2B22','#2E6F95','#7A4E9A','#2F7D5B','#B23B3B','#4E6B1F','#5B6B7A'];
const layers = [], picks = [], els = [], list = document.getElementById('list'), gpx = {};
window.HH_GPX = (file, text) => { gpx[file] = text; };
const all = L.latLngBounds();
function profile(ele) {
  const W = 300, H = 56, lo = Math.min(...ele), hi = Math.max(...ele), n = ele.length - 1;
  const y = v => H - 4 - (v - lo) / Math.max(hi - lo, 1) * (H - 10);
  let d = `M0 ${H}`; ele.forEach((v, i) => d += ` L${(i / n * W).toFixed(1)} ${y(v).toFixed(1)}`);
  return `<svg class="prof" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-label="Elevation ${lo}–${hi} m"><path d="${d} L${W} ${H} Z"/></svg>`;
}
routes.forEach((r, i) => {
  const color = colors[i % colors.length];
  const casing = L.polyline(r.path, { color: '#fff', weight: 6, opacity: .7, interactive: false });
  const line = L.polyline(r.path, { color, weight: 3.5, opacity: .9, interactive: false });
  const grp = L.layerGroup([casing, line]).addTo(map);
  all.extend(line.getBounds());
  const lay = { casing, line, grp, color, r, ll: r.path.map(p => L.latLng(p)), visible: true };
  layers.push(lay);
  const pin = L.marker(r.path[0], { keyboard: false, riseOnHover: true, zIndexOffset: 1000 - i,
    icon: L.divIcon({ className: '', html: `<span class="pin" style="background:${color}">${i + 1}</span>`, iconSize: [26, 26], iconAnchor: [13, 13] }) })
    .bindTooltip(`${i + 1}. ${esc(r.name)} · ${r.km.toFixed(1)} km · ${Math.round(r.gain)} m`, { direction: 'top', offset: [0, -12] })
    .addTo(map);
  lay.pin = pin;
  const d = document.createElement('div'); d.className = 'r'; d.tabIndex = 0;
  d.innerHTML = `<span class="n">${i + 1}</span><div><b>${esc(r.name)}</b>
    <dl class="stats"><div><dt>Length</dt><dd>${r.km.toFixed(1)} km</dd></div>
    <div><dt>Climbing</dt><dd>${Math.round(r.gain)} m</dd></div>
    <div><dt>Paved</dt><dd>${Math.round(r.paved_frac * 100)}%</dd></div>
    <div><dt>Per km</dt><dd>${Math.round(r.gain_per_km)} m</dd></div></dl>
    <div class="st">Start: ${esc(r.start)}${r.drive_min ? ` · ${Math.round(r.drive_min)} min drive` : ''}</div>
    ${profile(r.ele)}
    <div class="acts"><button type="button" class="copy">Copy GPX</button>
    ${local ? `<button type="button" class="dlg">Download GPX</button>` : `<button type="button" class="dl" hidden>Download GPX (zip)</button>`}
    <a href="https://www.google.com/maps/dir/?api=1&destination=${r.start_ll[0]},${r.start_ll[1]}">Directions to start</a></div></div>`;
  const pick = picks[i] = () => {
    document.querySelectorAll('.pin').forEach((p, j) => p.classList.toggle('on', j === i));
    document.querySelectorAll('.r').forEach(x => x.classList.remove('on')); d.classList.add('on');
    layers.forEach((l, j) => { const on = j === i;
      l.line.setStyle({ weight: on ? 5 : 2.5, opacity: on ? 1 : .45 }); l.casing.setStyle({ opacity: on ? .9 : .3 }); });
    layers[i].casing.bringToFront(); layers[i].line.bringToFront();
    map.fitBounds(line.getBounds(), { padding: [24, 24] });
    if (!gpx[r.file]) loadJs(`gpx/${r.file}.js`);
  };
  d.addEventListener('click', e => { if (!e.target.closest('a,button')) pick(); });
  d.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target === d) pick(); });
  d.querySelector('.copy').addEventListener('click', async e => {
    const b = e.currentTarget;
    if (!gpx[r.file]) { b.textContent = 'Loading, tap again'; return; }
    try { await navigator.clipboard.writeText(gpx[r.file]); b.textContent = 'Copied'; }
    catch { b.textContent = 'Copy blocked by browser'; }
    setTimeout(() => b.textContent = 'Copy GPX', 2000);
  });
  const dlg = d.querySelector('.dlg');
  if (dlg) dlg.addEventListener('click', e => {  // a blob link: works from a single file, and on phones
    const b = e.currentTarget;
    if (!gpx[r.file]) { loadJs(`gpx/${r.file}.js`); b.textContent = 'Loading, tap again'; setTimeout(() => b.textContent = 'Download GPX', 1500); return; }
    const a = document.createElement('a'), url = URL.createObjectURL(new Blob([gpx[r.file]], { type: 'application/gpx+xml' }));
    a.href = url; a.download = r.file; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  });
  const dl = d.querySelector('.dl');
  if (dl) {
    dlReady.then(ns => { if (ns) dl.hidden = false; });
    dl.addEventListener('click', async e => {
      const b = e.currentTarget, ns = await dlReady;
      if (!gpx[r.file]) { b.textContent = 'Loading, tap again'; return; }
      try {
        await ns.save({ filename: r.file.replace(/\.gpx$/, '.zip'), data: zip([[r.file, gpx[r.file]]]) });
        b.textContent = 'Saved';
      } catch (err) {
        b.textContent = err && err.code === 'declined' ? 'Download GPX (zip)' : 'Download unavailable';
      }
      setTimeout(() => b.textContent = 'Download GPX (zip)', 2500);
    });
  }
  pin.on('click', () => { pick(); d.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); });
  list.appendChild(d); els[i] = d;
});
map.fitBounds(all, { padding: [20, 20] });

// ---- sorting (numbers stay fixed, so they keep matching the pins on the map) ----
let sortKey = 'gain_per_km', desc = true;
const sortBtns = document.querySelectorAll('.sort [data-k]'), dirBtn = document.querySelector('.sort .dir');
function applySort() {
  const order = routes.map((r, i) => i).sort((a, b) => (routes[a][sortKey] - routes[b][sortKey]) * (desc ? -1 : 1));
  order.forEach(i => list.appendChild(els[i]));
  sortBtns.forEach(b => b.setAttribute('aria-pressed', b.dataset.k === sortKey));
  dirBtn.textContent = desc ? '↓' : '↑';
  dirBtn.setAttribute('aria-label', desc ? 'Highest first; reverse' : 'Lowest first; reverse');
  try { localStorage.setItem('hh-sort', JSON.stringify([sortKey, desc])); } catch {}
}
sortBtns.forEach(b => b.addEventListener('click', () => {
  if (b.dataset.k === sortKey) desc = !desc; else { sortKey = b.dataset.k; desc = sortKey !== 'km'; }
  applySort();
}));
dirBtn.addEventListener('click', () => { desc = !desc; applySort(); });
try { const v = JSON.parse(localStorage.getItem('hh-sort')); if (v && routes[0][v[0]] !== undefined) [sortKey, desc] = v; } catch {}
applySort();

// ---- filters ----
const $ = id => document.getElementById(id);
const ext = k => [Math.min(...routes.map(r => r[k])), Math.max(...routes.map(r => r[k]))];
const [kmLo, kmHi] = routes.length ? ext('km').map((v, j) => j ? Math.ceil(v) : Math.floor(v)) : [0, 0];
const pavHi = routes.length ? Math.ceil(ext('paved_frac')[1] * 100) : 0;
const gainHi = routes.length ? Math.ceil(ext('gain')[1] / 25) * 25 : 0;
const gpkHi = routes.length ? Math.ceil(ext('gain_per_km')[1]) : 0;
const areaNames = [...new Set(routes.map(r => r.name))];
const def = { kmin: kmLo, kmax: kmHi, pav: pavHi, gain: 0, gpk: 0, off: [] };
let F = { ...def };
try { const v = JSON.parse(localStorage.getItem('hh-filter')); if (v) F = { ...def, ...v }; } catch {}
[['f-kmin', kmLo, kmHi], ['f-kmax', kmLo, kmHi], ['f-pav', 0, pavHi], ['f-gain', 0, gainHi], ['f-gpk', 0, gpkHi]]
  .forEach(([id, lo, hi]) => { $(id).min = lo; $(id).max = hi; });
const areaBox = $('f-areas');
areaNames.forEach(a => { const b = document.createElement('button'); b.type = 'button'; b.textContent = a;
  b.addEventListener('click', () => { F.off = F.off.includes(a) ? F.off.filter(x => x !== a) : [...F.off, a]; applyFilter(); });
  areaBox.appendChild(b); });
function pass(r) {
  return r.km >= F.kmin && r.km <= F.kmax + 0.05 && r.paved_frac * 100 <= F.pav + 0.05 &&
    r.gain >= F.gain && r.gain_per_km >= F.gpk && !F.off.includes(r.name);
}
function applyFilter() {
  if (F.kmin > F.kmax) [F.kmin, F.kmax] = [F.kmax, F.kmin];
  $('f-kmin').value = F.kmin; $('f-kmax').value = F.kmax; $('f-pav').value = F.pav;
  $('f-gain').value = F.gain; $('f-gpk').value = F.gpk;
  $('o-len').textContent = `${F.kmin}–${F.kmax} km`; $('o-pav').textContent = `${F.pav}%`;
  $('o-gain').textContent = `${F.gain} m`; $('o-gpk').textContent = `${F.gpk} m/km`;
  [...areaBox.children].forEach(b => b.setAttribute('aria-pressed', !F.off.includes(b.textContent)));
  let n = 0;
  layers.forEach((l, i) => {
    const ok = pass(l.r); l.visible = ok; els[i].hidden = !ok; if (ok) n++;
    if (ok) { if (!map.hasLayer(l.grp)) l.grp.addTo(map); if (!map.hasLayer(l.pin)) l.pin.addTo(map); }
    else { map.removeLayer(l.grp); map.removeLayer(l.pin); }
  });
  $('o-count').textContent = `${n} of ${routes.length} loops`;
  try { localStorage.setItem('hh-filter', JSON.stringify(F)); } catch {}
}
[['f-kmin', 'kmin'], ['f-kmax', 'kmax'], ['f-pav', 'pav'], ['f-gain', 'gain'], ['f-gpk', 'gpk']]
  .forEach(([id, k]) => $(id).addEventListener('input', () => { F[k] = +$(id).value; applyFilter(); }));
$('f-reset').addEventListener('click', () => { F = { ...def, off: [] }; applyFilter(); });
$('f-zoom').addEventListener('click', () => {
  const b = L.latLngBounds(); layers.forEach(l => { if (l.visible) b.extend(l.line.getBounds()); });
  if (b.isValid()) map.fitBounds(b, { padding: [20, 20] });
});
applyFilter();

// ---- picking routes on the map: generous hit area, hover preview, chooser where routes overlap ----
const coarse = matchMedia('(pointer: coarse)').matches;
const TOL = coarse ? 24 : 14;
function hits(pt) {
  const out = [];
  layers.forEach((l, i) => {
    if (!l.visible || !map.getBounds().pad(0.2).intersects(l.line.getBounds())) return;
    let best = Infinity, prev = null;
    for (const ll of l.ll) {
      const p = map.latLngToContainerPoint(ll);
      if (prev) best = Math.min(best, L.LineUtil.pointToSegmentDistance(pt, prev, p));
      prev = p;
      if (best < 2) break;
    }
    if (best <= TOL) out.push([best, i]);
  });
  return out.sort((a, b) => a[0] - b[0]).map(h => h[1]);
}
const choose = i => { picks[i](); els[i].scrollIntoView({ block: 'nearest', behavior: 'smooth' }); map.closePopup(); };
let hover = -1;
const tip = L.tooltip({ className: 'hh-tip', direction: 'top', offset: [0, -10] });
function setHover(i, latlng) {
  if (i !== hover) {
    if (hover >= 0 && !els[hover].classList.contains('on')) layers[hover].line.setStyle({ weight: list.querySelector('.r.on') ? 2.5 : 3.5 });
    hover = i;
    if (i >= 0) { layers[i].line.setStyle({ weight: 6 }); layers[i].line.bringToFront(); }
  }
  map.getContainer().classList.toggle('hh-hit', i >= 0);
  if (i >= 0) { const r = layers[i].r;
    tip.setLatLng(latlng).setContent(`${i + 1}. ${esc(r.name)} · ${r.km.toFixed(1)} km · ${Math.round(r.gain)} m`);
    if (!map.hasLayer(tip)) tip.addTo(map);
  } else if (map.hasLayer(tip)) map.removeLayer(tip);
}
let raf = 0;
if (!coarse) map.on('mousemove', e => {
  if (raf) return;
  raf = requestAnimationFrame(() => { raf = 0; const h = hits(e.containerPoint); setHover(h.length ? h[0] : -1, e.latlng); });
});
map.on('mouseout', () => setHover(-1));
map.on('click', e => {
  const h = hits(e.containerPoint);
  if (h.length === 1) return choose(h[0]);
  if (h.length > 1) {
    const box = document.createElement('div'); box.className = 'pick-list';
    h.forEach(i => { const r = layers[i].r, b = document.createElement('button');
      b.innerHTML = `<i style="background:${layers[i].color}"></i><span><b>${i + 1}.</b> ${esc(r.name)} · ${r.km.toFixed(1)} km · ${Math.round(r.gain)} m</span>`;
      b.addEventListener('click', () => choose(i)); box.appendChild(b); });
    L.popup({ closeButton: false, offset: [0, -4] }).setLatLng(e.latlng).setContent(box).openOn(map);
  }
});
refresh();
}
</script></body></html>
"""
