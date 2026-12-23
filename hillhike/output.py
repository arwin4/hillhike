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


# The wordmark, as in the map app (web/src/components/Logo.tsx): Outfit ExtraBold outlines
# (SIL OFL 1.1), "Flat" fallen over backwards and seen in perspective.
LOGO = ('<svg viewBox="0.3 -20.4 120.6 21.0" height="20" aria-hidden="true" style="display:block">'
        '<path fill="#1E2B22" d="M6.70 0.00L6.70 -20.11L11.81 -20.11L11.81 0.00ZM0.51 -15.86L0.51 -20.25L18.02 -20.25L18.02 -15.86ZM26.56 0.33Q24.33 0.33 22.56 -0.63Q20.79 -1.59 19.77 -3.26Q18.75 -4.93 18.75 -7.01Q18.75 -9.10 19.76 -10.74Q20.77 -12.38 22.54 -13.34Q24.31 -14.29 26.54 -14.29Q28.78 -14.29 30.54 -13.34Q32.30 -12.39 33.32 -10.74Q34.34 -9.10 34.34 -7.01Q34.34 -4.93 33.33 -3.26Q32.32 -1.59 30.56 -0.63Q28.80 0.33 26.56 0.33ZM26.54 -4.11Q27.37 -4.11 27.99 -4.47Q28.61 -4.83 28.95 -5.48Q29.29 -6.13 29.29 -6.99Q29.29 -7.85 28.94 -8.49Q28.58 -9.14 27.98 -9.50Q27.37 -9.85 26.54 -9.85Q25.74 -9.85 25.12 -9.49Q24.50 -9.12 24.15 -8.47Q23.80 -7.83 23.80 -6.97Q23.80 -6.13 24.15 -5.48Q24.50 -4.83 25.12 -4.47Q25.74 -4.11 26.54 -4.11ZM42.88 0.33Q40.65 0.33 38.88 -0.63Q37.12 -1.59 36.09 -3.26Q35.07 -4.93 35.07 -7.01Q35.07 -9.10 36.08 -10.74Q37.09 -12.38 38.86 -13.34Q40.63 -14.29 42.86 -14.29Q45.11 -14.29 46.86 -13.34Q48.62 -12.39 49.64 -10.74Q50.66 -9.10 50.66 -7.01Q50.66 -4.93 49.65 -3.26Q48.64 -1.59 46.88 -0.63Q45.13 0.33 42.88 0.33ZM42.86 -4.11Q43.69 -4.11 44.31 -4.47Q44.93 -4.83 45.27 -5.48Q45.61 -6.13 45.61 -6.99Q45.61 -7.85 45.26 -8.49Q44.91 -9.14 44.30 -9.50Q43.69 -9.85 42.86 -9.85Q42.06 -9.85 41.44 -9.49Q40.82 -9.12 40.47 -8.47Q40.12 -7.83 40.12 -6.97Q40.12 -6.13 40.47 -5.48Q40.82 -4.83 41.44 -4.47Q42.06 -4.11 42.86 -4.11ZM57.23 -0.00L66.68 -10.50L71.46 -10.50L63.87 -0.00ZM66.09 -4.75L67.76 -6.96L78.39 -6.96L77.48 -4.75ZM69.16 -8.79L70.45 -10.50L80.26 -10.50L79.59 -8.79ZM79.11 -0.00L82.50 -10.71L87.12 -10.71L85.59 -0.00ZM96.93 -0.00L96.31 -0.00L95.70 -0.00L95.12 -0.00L94.55 -0.00L93.99 -0.06L93.45 -0.18L92.93 -0.31L92.42 -0.47L91.95 -0.64L91.50 -0.82L91.09 -1.02L90.70 -1.23L90.34 -1.46L90.02 -1.69L89.72 -1.94L89.46 -2.19L89.22 -2.46L89.02 -2.73L88.86 -3.00L88.74 -3.28L88.64 -3.56L88.59 -3.85L88.56 -4.14L88.56 -4.43L88.60 -4.72L88.67 -4.99L88.76 -5.26L88.88 -5.51L89.03 -5.75L89.21 -5.98L89.41 -6.20L89.64 -6.41L89.89 -6.60L90.15 -6.79L90.44 -6.96L90.74 -7.12L91.07 -7.26L91.41 -7.40L91.77 -7.52L92.14 -7.63L92.54 -7.73L92.94 -7.82L93.36 -7.89L93.79 -7.95L94.23 -8.00L94.69 -8.03L95.16 -8.05L95.65 -8.06L95.98 -8.05L96.31 -8.04L96.63 -8.03L96.94 -8.00L97.25 -7.97L97.56 -7.94L97.86 -7.89L98.15 -7.84L98.44 -7.79L98.71 -7.72L98.98 -7.66L99.24 -7.58L99.49 -7.50L99.73 -7.42L99.95 -7.33L100.17 -7.23L100.38 -7.13L100.57 -7.02L100.75 -6.91L100.91 -6.80L101.05 -6.68L101.18 -6.55L101.29 -6.42L101.38 -6.29L102.70 -2.34L102.70 -2.17L102.68 -2.00L102.64 -1.84L102.57 -1.67L102.48 -1.52L102.36 -1.36L102.22 -1.21L102.06 -1.06L101.87 -0.92L101.66 -0.79L101.44 -0.66L101.19 -0.54L100.93 -0.43L100.65 -0.32L100.34 -0.23L100.02 -0.14L99.68 -0.06L99.33 -0.00L98.95 -0.00L98.57 -0.00L98.17 -0.00L97.77 -0.00L97.35 -0.00L96.93 -0.00ZM97.78 -2.76L98.14 -2.77L98.48 -2.79L98.79 -2.83L99.09 -2.88L99.36 -2.95L99.61 -3.04L99.83 -3.13L100.03 -3.25L100.21 -3.37L100.35 -3.50L100.47 -3.64L100.55 -3.78L100.60 -3.94L100.62 -4.10L100.62 -4.26L100.58 -4.43L100.54 -4.55L100.49 -4.66L100.43 -4.77L100.36 -4.87L100.28 -4.97L100.18 -5.06L100.08 -5.15L99.97 -5.24L99.85 -5.32L99.72 -5.40L99.58 -5.47L99.44 -5.54L99.29 -5.60L99.12 -5.66L98.96 -5.71L98.78 -5.76L98.60 -5.81L98.41 -5.85L98.22 -5.88L98.02 -5.90L97.82 -5.92L97.61 -5.94L97.40 -5.95L97.18 -5.95L96.96 -5.95L96.76 -5.94L96.56 -5.92L96.36 -5.90L96.18 -5.88L96.00 -5.85L95.83 -5.81L95.66 -5.76L95.50 -5.71L95.35 -5.66L95.21 -5.60L95.08 -5.54L94.96 -5.47L94.85 -5.39L94.74 -5.32L94.65 -5.23L94.56 -5.15L94.49 -5.05L94.43 -4.96L94.39 -4.86L94.35 -4.76L94.33 -4.66L94.32 -4.55L94.33 -4.43L94.34 -4.32L94.38 -4.21L94.42 -4.10L94.47 -3.99L94.54 -3.89L94.62 -3.79L94.72 -3.69L94.82 -3.59L94.94 -3.50L95.07 -3.41L95.21 -3.33L95.36 -3.25L95.52 -3.18L95.69 -3.11L95.87 -3.05L96.06 -2.99L96.26 -2.94L96.46 -2.89L96.67 -2.85L96.88 -2.82L97.10 -2.79L97.32 -2.78L97.55 -2.77L97.78 -2.76ZM101.64 -0.00L100.92 -2.52L101.16 -4.53L99.84 -6.31L99.38 -7.93L104.38 -7.93L107.98 -0.00ZM114.23 -0.00L107.84 -10.30L112.54 -10.30L120.71 -0.00ZM107.18 -5.95L106.16 -7.93L117.57 -7.93L119.35 -5.95Z"/></svg>')


def font_css():
    """@font-face rule for Outfit (variable weight, Latin), the map app's heading face, embedded as
    base64 so the page stays one file. SIL Open Font License, see static/fonts/OFL-outfit.txt.
    Switzer, the app's text face, may not be redistributed, so the offline page uses Outfit only."""
    from pathlib import Path as _P
    data = base64.b64encode((_P(__file__).parent / "static" / "fonts" / "outfit-latin.woff2").read_bytes()).decode()
    return ('@font-face{font-family:"Outfit";font-style:normal;font-weight:100 900;font-display:swap;'
            f'src:url(data:font/woff2;base64,{data}) format("woff2")}}')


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
            .replace("__LOGO__", LOGO)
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
<meta name="theme-color" content="#FFFFFF">
<title>__TITLE__ · Too Flat</title>
<style>__LEAFLET_CSS__</style>
<style>__FONT_CSS__</style>
<style>
/* Too Flat, "Ink and sun" (docs/site/BRIEF.md): warm paper ground #F4F1E9, white surfaces, ink #1E2B22,
   sun #E9A23B for fills and the one primary action, sun ink #93520F for text accents (5.3:1 on
   paper). Type: Outfit, the map app's heading face (web/). Touch targets 44px. Phone first. */
:root{--bg:#F4F1E9;--surface:#FFFFFF;--subtle:#EDE9DF;--line:#E2DCCF;--edge:#CBC3B3;--ink:#1E2B22;--ink2:#46463F;
  --mute:#5F5D55;--sun:#E9A23B;--sunink:#93520F;--suntint:#FCEFD9;--moss:#D6E6C5;--sky:#CFE2EA;--heather:#E7D7EA;--clay:#F2D8C2;
  --shadow:0 1px 2px rgba(30,43,34,.08);--lift:0 6px 18px rgba(30,43,34,.10);
  --font-text:"Outfit",system-ui,-apple-system,"Segoe UI",sans-serif;--font-display:var(--font-text);color-scheme:light}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/21px var(--font-text);
  display:grid;grid-template-columns:minmax(0,400px) minmax(0,1fr);grid-template-rows:56px minmax(0,1fr);
  grid-template-areas:"head map" "side map";height:100dvh}
button,select{font:inherit;color:inherit}
:focus-visible{outline:3px solid var(--sun);outline-offset:2px}
.top{grid-area:head;display:flex;align-items:center;gap:8px;padding:0 16px;background:var(--surface);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:8px;min-height:44px;font-size:18px;font-weight:700;letter-spacing:-.01em;color:var(--ink);text-decoration:none}
.brand svg{flex:none}
#side{grid-area:side;overflow:auto;background:var(--bg);border-right:1px solid var(--line);overscroll-behavior:contain}
#map{grid-area:map;height:100%;background:#E6E9EE}
.intro{padding:16px 16px 4px}
h1{font:700 28px/32px var(--font-display);letter-spacing:-.02em;margin:0}
.intro p{margin:2px 0 0;color:var(--ink2);font-size:14px;line-height:19px}
.tools{position:sticky;top:0;z-index:2;display:flex;gap:8px;align-items:center;padding:10px 16px;background:var(--bg)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:0 16px;border-radius:20px;
  border:1px solid var(--edge);background:var(--surface);color:var(--ink);font-size:15px;font-weight:600;cursor:pointer;text-decoration:none;white-space:nowrap}
.btn:hover{border-color:var(--ink)}
.btn.primary{background:var(--sun);border-color:var(--sun)}
.btn.primary:hover{background:#DD9530;border-color:#DD9530}
.btn svg{flex:none}
.badge{min-width:22px;height:22px;padding:0 6px;border-radius:11px;background:var(--sun);font-size:13px;line-height:22px;text-align:center}
.badge[hidden]{display:none}
.sortsel{position:relative;margin-left:auto}
.sortsel select{appearance:none;-webkit-appearance:none;min-height:44px;padding:0 36px 0 14px;border-radius:20px;border:1px solid var(--edge);
  background:var(--surface);font-size:15px;font-weight:600;cursor:pointer;max-width:100%}
.sortsel::after{content:"";position:absolute;right:15px;top:50%;width:7px;height:7px;margin-top:-6px;border:solid var(--ink);border-width:0 2px 2px 0;transform:rotate(45deg);pointer-events:none}
.flt{margin:0 16px 8px;padding:16px;background:var(--surface);border:1px solid var(--line);border-radius:10px;display:grid;gap:16px}
.flt[hidden]{display:none}
.fl{display:grid;gap:2px}
.fl .lab{display:flex;justify-content:space-between;gap:8px;font-size:14px;line-height:19px;color:var(--ink2)}
.fl output{color:var(--ink);font-weight:700;font-variant-numeric:tabular-nums}
.rng{position:relative;height:44px}
.rng .track,.rng .fill{position:absolute;top:20px;height:4px;border-radius:2px}
.rng .track{left:11px;right:11px;background:var(--line)}
.rng .fill{background:var(--sun)}
.rng input{position:absolute;inset:0;width:100%;height:44px;margin:0;background:none;appearance:none;-webkit-appearance:none;pointer-events:none}
.rng input::-webkit-slider-runnable-track{height:44px;background:none}
.rng input::-moz-range-track{height:44px;background:none}
.rng input::-webkit-slider-thumb{-webkit-appearance:none;pointer-events:auto;width:24px;height:24px;margin-top:10px;border-radius:50%;background:var(--surface);border:2px solid var(--ink);box-shadow:var(--shadow);cursor:pointer}
.rng input::-moz-range-thumb{pointer-events:auto;width:20px;height:20px;border-radius:50%;background:var(--surface);border:2px solid var(--ink);cursor:pointer}
.rng input:focus-visible{outline:none}
.rng input:focus-visible::-webkit-slider-thumb{outline:3px solid var(--sun);outline-offset:2px}
.rng input:focus-visible::-moz-range-thumb{outline:3px solid var(--sun);outline-offset:2px}
.areas{display:flex;flex-wrap:wrap;gap:8px}
.areas button{min-height:44px;padding:0 14px;border-radius:20px;border:1px solid var(--edge);background:var(--surface);font-size:14px;font-weight:600;cursor:pointer}
.areas button[aria-pressed=true]{background:var(--suntint);border-color:var(--sun)}
.areas button[aria-pressed=false]{color:var(--mute);text-decoration:line-through}
.frow{display:flex;gap:8px;justify-content:flex-end}
#list{display:grid;gap:10px;padding:4px 16px 16px}
.r[hidden]{display:none}
.r{position:relative;padding:6px 6px 14px;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);cursor:pointer;
  display:grid;grid-template-columns:38px minmax(0,1fr);gap:0 10px;transition:box-shadow .15s,transform .15s}
.r>.n{justify-self:end}.r>div:not(.pv){padding-right:10px}
.pv{grid-column:1/-1;position:relative;height:156px;margin-bottom:12px;border-radius:10px;overflow:hidden;background:var(--moss)}
.pv svg{display:block;width:100%;height:100%}
.pv .rl{fill:none;stroke-width:3.5;stroke-linejoin:round;stroke-linecap:round;vector-effect:non-scaling-stroke}
.pv .rc{fill:none;stroke:#fff;stroke-width:7;stroke-linejoin:round;opacity:.9;vector-effect:non-scaling-stroke}
.tag{position:absolute;left:0;bottom:12px;display:flex;align-items:center;gap:4px;height:30px;padding:0 16px 0 10px;background:var(--sun);color:var(--ink);
  font:700 15px/1 var(--font-display);font-variant-numeric:tabular-nums;clip-path:polygon(0 0,100% 0,calc(100% - 10px) 50%,100% 100%,0 100%)}
.r.on .pv{display:none}
.r.on{padding-top:14px}
.r:hover{box-shadow:var(--lift);transform:translateY(-1px)}
.r{scroll-margin:72px 0 16px}
.r.on{border-color:var(--ink);box-shadow:0 0 0 1px var(--ink),var(--lift);transform:none;cursor:default}
.r:focus-visible{outline-offset:2px}
.n{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums}
.r h2{margin:2px 0 0;font:700 19px/24px var(--font-display);letter-spacing:-.01em}
.r .sub{margin:2px 0 0;font-size:14px;line-height:19px;color:var(--ink2)}
.stats{margin:10px 0 0;display:grid;grid-template-columns:repeat(4,auto);justify-content:start;gap:4px 18px}
.stats dt{font-size:11px;line-height:16px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}
.stats dd{margin:0;font-size:18px;line-height:23px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.prof{display:none;width:100%;height:64px;margin-top:12px}
.r.on .prof{display:block}
.prof .a{fill:var(--suntint)}
.prof .l{fill:none;stroke:var(--ink);stroke-width:2;vector-effect:non-scaling-stroke;stroke-linejoin:round}
.pax{display:none;justify-content:space-between;font-size:12px;line-height:16px;color:var(--mute);font-variant-numeric:tabular-nums}
.r.on .pax{display:flex}
.acts{display:none;grid-column:1/-1;gap:8px;flex-wrap:wrap;margin-top:12px}
.r.on .acts{display:flex}
.acts .primary{flex:1 1 100%}
.acts .btn:not(.primary){flex:1 1 0}
.empty{padding:24px 16px;text-align:center;color:var(--ink2)}
.empty[hidden]{display:none}
.about{margin:8px 16px 24px;font-size:13px;line-height:18px;color:var(--mute)}
.about summary{min-height:44px;display:flex;align-items:center;font-size:14px;font-weight:600;color:var(--ink2);cursor:pointer}
.about p{margin:0 0 8px}
.place{font:600 12px/1 var(--font-text);color:var(--ink2);text-shadow:0 0 3px #fff,0 0 3px #fff;white-space:nowrap}
.place.v{font-size:13px}
.pin{display:grid;place-items:center;width:26px;height:26px;border-radius:50%;color:#fff;font:700 12px/1 var(--font-text);border:2px solid #fff;box-shadow:0 1px 3px #0006;cursor:pointer}
.pin.on{transform:scale(1.25)}
.hh-tip{font-size:13px}
.pick-list{display:grid;gap:4px;min-width:210px}
.pick-list button{all:unset;cursor:pointer;min-height:44px;padding:0 8px;border-radius:10px;display:flex;gap:8px;align-items:center;font-size:13px}
.pick-list button:hover,.pick-list button:focus-visible{background:var(--subtle)}
.pick-list i{width:12px;height:12px;border-radius:50%;flex:none}
.leaflet-container.hh-hit{cursor:pointer}
.leaflet-container{font:inherit}
/* map controls in the site's own style */
.leaflet-bar{border:0!important;box-shadow:var(--shadow)!important;border-radius:20px!important;overflow:hidden}
.leaflet-bar a,.leaflet-bar a:hover{width:44px!important;height:44px!important;line-height:44px!important;font-size:22px!important;color:var(--ink)!important;border-color:var(--line)!important}
.leaflet-control-layers{border:1px solid var(--edge)!important;border-radius:20px!important;box-shadow:var(--shadow)!important}
.leaflet-control-layers-expanded{border-radius:10px!important;padding:8px 12px!important}
.leaflet-control-layers-toggle{background-image:none!important;width:auto!important;height:44px!important;display:flex!important;align-items:center;padding:0 16px;font-size:14px;font-weight:600;color:var(--ink)!important;text-decoration:none}
.leaflet-control-layers-toggle::after{content:"Background"}
.leaflet-control-layers label{min-height:36px;display:flex;align-items:center}
.leaflet-control-attribution{font-size:10px!important;line-height:13px!important;max-width:64%;background:rgba(255,255,255,.8)!important;padding:1px 4px}
.leaflet-control-attribution a{color:var(--ink2)!important}
.hh-attr-btn{display:none;position:absolute;left:8px;bottom:8px;z-index:1000;width:44px;height:44px;border-radius:50%;
  border:1px solid var(--edge);background:var(--surface);color:var(--ink);font:700 16px/1 Georgia,serif;cursor:pointer;box-shadow:var(--shadow)}
@media (max-width:700px){
  body{grid-template-columns:1fr;grid-template-rows:56px 40dvh minmax(0,1fr);grid-template-areas:"head" "map" "side"}
  .top{border-right:0}
  #side{border:0}
  .leaflet-control-zoom{display:none}
  .leaflet-control-attribution{max-width:70%}
  .hh-attr-btn{display:block}
  .hh-attr-closed .leaflet-control-attribution{font-size:0!important;line-height:0!important;padding:0!important;background:none!important}}
</style></head><body>
<header class="top"><a class="brand" href="../" aria-label="Too Flat, the map of all loops">__LOGO__</a></header>
<main id="side">
<div class="intro"><h1>__TITLE__</h1><p id="o-count" aria-live="polite"></p></div>
<div class="tools">
  <button type="button" class="btn" id="f-open" aria-expanded="false" aria-controls="flt">Filters <span class="badge" id="f-n" hidden></span></button>
  <label class="sortsel"><select id="sort" aria-label="Sort loops">
    <option value="gain_per_km,1">Steepest first</option><option value="gain,1">Most climbing</option>
    <option value="km,0">Shortest first</option><option value="km,1">Longest first</option></select></label>
</div>
<form class="flt" id="flt" hidden onsubmit="return false">
  <div class="fl"><span class="lab">Length <output id="o-len"></output></span>
    <div class="rng" id="r-len"><span class="track"></span><span class="fill"></span>
    <input type="range" id="f-kmin" step="1" aria-label="Shortest length, km"><input type="range" id="f-kmax" step="1" aria-label="Longest length, km"></div></div>
  <div class="fl"><span class="lab">Climbing at least <output id="o-gain"></output></span>
    <div class="rng"><span class="track"></span><span class="fill"></span><input type="range" id="f-gain" step="25" aria-label="Climbing at least, m"></div></div>
  <div class="fl"><span class="lab">Climbing per km at least <output id="o-gpk"></output></span>
    <div class="rng"><span class="track"></span><span class="fill"></span><input type="range" id="f-gpk" step="1" aria-label="Climbing per km at least, m"></div></div>
  <div class="fl"><span class="lab">Paved at most <output id="o-pav"></output></span>
    <div class="rng"><span class="track"></span><span class="fill"></span><input type="range" id="f-pav" step="1" aria-label="Paved at most, percent"></div></div>
  <div class="fl"><span class="lab">Areas</span><div class="areas" id="f-areas" role="group" aria-label="Areas"></div></div>
  <div class="frow"><button type="button" class="btn" id="f-reset">Reset</button><button type="button" class="btn primary" id="f-done">Show loops</button></div>
</form>
<div id="list"></div>
<div class="empty" id="empty" hidden><p>No loops match these filters.</p><button type="button" class="btn" id="e-reset">Reset filters</button></div>
<details class="about"><summary>About this map</summary>
<p>The built-in background shows relief from __RELIEF_TEXT__ elevation data, with land cover and paths from OpenStreetMap
(brown dashes unpaved, grey paved). Paths appear when you zoom in. __SUBTITLE__</p>
</details>
</main><div id="map" role="region" aria-label="Map of the loops"></div>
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

// ---- downloads inside a Claude viewer (.gpx is not an allowed type there, so it is wrapped in a zip) ----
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
const layers = [], picks = [], els = [], list = document.getElementById('list'), gpx = {}, waiting = {};
window.HH_GPX = (file, text) => { gpx[file] = text; (waiting[file] || []).forEach(f => f(text)); delete waiting[file]; };
const getGpx = file => gpx[file] ? Promise.resolve(gpx[file]) : new Promise(res => {
  // a bundled file runs at once, inside loadJs, so register before loading
  const first = !waiting[file]; (waiting[file] = waiting[file] || []).push(res);
  if (first) loadJs(`gpx/${file}.js`);
});
const all = L.latLngBounds();
function profile(r) {
  const ele = r.ele, W = 300, H = 64, lo = Math.min(...ele), hi = Math.max(...ele), n = ele.length - 1;
  const y = v => H - 3 - (v - lo) / Math.max(hi - lo, 1) * (H - 8);
  let d = ''; ele.forEach((v, i) => d += `${i ? 'L' : 'M'}${(i / n * W).toFixed(1)} ${y(v).toFixed(1)}`);
  return `<svg class="prof" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Elevation profile, ${Math.round(lo)} to ${Math.round(hi)} m">` +
    `<path class="a" d="${d}L${W} ${H}L0 ${H}Z"/><path class="l" d="${d}"/></svg>` +
    `<div class="pax"><span>0 km · ${Math.round(lo)}–${Math.round(hi)} m</span><span>${r.km.toFixed(1)} km</span></div>`;
}
// "parking near Aldbury (parking)" reads as "Aldbury"; the kind goes in the line below
function startName(r) {
  const s = String(r.start), kind = (s.match(/\(([^)]+)\)\s*$/) || [])[1] || '';
  const name = s.replace(/\s*\([^)]*\)\s*$/, '').replace(/^parking near\s+/i, '').replace(/,.*$/, '');
  return { name: name || s, kind: kind === 'parking' ? 'car park' : kind };
}
// a small map of the loop on its own area's relief image, for the card; the image is
// turned into one blob URL per area so eleven previews don't each hold a copy of it
const areaImg = {};
function areaUrl(k) {
  if (areaImg[k]) return areaImg[k];
  const src = asset(`basemap/${k}.jpg`);
  if (!src.startsWith('data:')) return areaImg[k] = src;
  const [head, b64] = src.split(','), bin = atob(b64), u8 = new Uint8Array(bin.length);
  for (let j = 0; j < bin.length; j++) u8[j] = bin.charCodeAt(j);
  return areaImg[k] = URL.createObjectURL(new Blob([u8], { type: head.slice(5).split(';')[0] }));
}
function preview(r, color) {
  const lat0 = r.path[0][0] * Math.PI / 180, kx = Math.cos(lat0);
  const X = lo => lo * kx, Y = la => -la;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const [la, lo] of r.path) { x0 = Math.min(x0, X(lo)); x1 = Math.max(x1, X(lo)); y0 = Math.min(y0, Y(la)); y1 = Math.max(y1, Y(la)); }
  // grow the box to the preview's shape (about 2.2:1) so the whole loop shows
  const pad = Math.max(x1 - x0, y1 - y0) * .1; x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
  const A = 2.2, w = x1 - x0, h = y1 - y0;
  if (w / h < A) { const g = (h * A - w) / 2; x0 -= g; x1 += g; } else { const g = (w / A - h) / 2; y0 -= g; y1 += g; }
  const b = areas[r.area];
  const img = b ? `<image href="${areaUrl(r.area)}" x="${X(b[0][1])}" y="${Y(b[1][0])}" width="${X(b[1][1]) - X(b[0][1])}" height="${b[1][0] - b[0][0]}" preserveAspectRatio="none"/>` : '';
  const pts = r.path.filter((_, j) => j % 2 === 0 || j === r.path.length - 1).map(([la, lo]) => `${X(lo).toFixed(5)},${Y(la).toFixed(5)}`).join(' ');
  const [sx, sy] = [X(r.path[0][1]), Y(r.path[0][0])], rad = (x1 - x0) * .018;
  return `<div class="pv" aria-hidden="true"><svg viewBox="${x0} ${y0} ${x1 - x0} ${y1 - y0}" preserveAspectRatio="xMidYMid slice">${img}` +
    `<polyline class="rc" points="${pts}"/><polyline class="rl" stroke="${color}" points="${pts}"/>` +
    `<circle cx="${sx}" cy="${sy}" r="${rad}" fill="#fff" stroke="${color}" stroke-width="${rad * .55}"/></svg>` +
    `<span class="tag">↑ ${Math.round(r.gain)} m</span></div>`;
}
const dlIcon = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>';
function flash(b, text, back, ms = 2000) { b.textContent = text; setTimeout(() => { b.innerHTML = back; }, ms); }
routes.forEach((r, i) => {
  const color = colors[i % colors.length];
  const casing = L.polyline(r.path, { color: '#fff', weight: 6, opacity: .7, interactive: false });
  const line = L.polyline(r.path, { color, weight: 3.5, opacity: .9, interactive: false });
  const grp = L.layerGroup([casing, line]).addTo(map);
  all.extend(line.getBounds());
  const lay = { casing, line, grp, color, r, ll: r.path.map(p => L.latLng(p)), visible: true };
  layers.push(lay);
  const st = startName(r);
  const pin = L.marker(r.path[0], { keyboard: false, riseOnHover: true, zIndexOffset: 1000 - i,
    icon: L.divIcon({ className: '', html: `<span class="pin" style="background:${color}">${i + 1}</span>`, iconSize: [26, 26], iconAnchor: [13, 13] }) })
    .bindTooltip(`${i + 1}. ${esc(st.name)} · ${r.km.toFixed(1)} km · ${Math.round(r.gain)} m`, { direction: 'top', offset: [0, -12] })
    .addTo(map);
  lay.pin = pin;
  const d = document.createElement('article'); d.className = 'r'; d.tabIndex = 0; d.dataset.route = i + 1;
  d.setAttribute('aria-label', `Loop ${i + 1}, from ${st.name}`);
  const dlLabel = `${dlIcon}Download GPX`;
  d.innerHTML = `${preview(r, color)}<span class="n" style="background:${color}" aria-hidden="true">${i + 1}</span><div>
    <h2>${esc(st.name)}</h2>
    <p class="sub">${esc(r.name)}${st.kind ? ` · ${esc(st.kind)}` : ''}${r.drive_min ? ` · ${Math.round(r.drive_min)} min drive` : ''}</p>
    <dl class="stats"><div><dt>Length</dt><dd>${r.km.toFixed(1)} km</dd></div>
    <div><dt>Climbing</dt><dd>${Math.round(r.gain)} m</dd></div>
    <div><dt>Per km</dt><dd>${Math.round(r.gain_per_km)} m</dd></div>
    <div><dt>Paved</dt><dd>${Math.round(r.paved_frac * 100)}%</dd></div></dl>
    ${profile(r)}</div>
    <div class="acts"><button type="button" class="btn primary" data-action="download">${dlLabel}</button>
    <a class="btn" href="https://www.google.com/maps/dir/?api=1&destination=${r.start_ll[0]},${r.start_ll[1]}" target="_blank" rel="noopener">Directions to start</a>
    <button type="button" class="btn" data-action="copy">Copy GPX</button></div>`;
  const pick = picks[i] = () => {
    document.querySelectorAll('.pin').forEach(p => p.classList.toggle('on', p.textContent === String(i + 1)));
    els.forEach(x => x.classList.remove('on')); d.classList.add('on');
    layers.forEach((l, j) => { const on = j === i;
      l.line.setStyle({ weight: on ? 5 : 2.5, opacity: on ? 1 : .45 }); l.casing.setStyle({ opacity: on ? .9 : .3 }); });
    layers[i].casing.bringToFront(); layers[i].line.bringToFront();
    map.fitBounds(line.getBounds(), { padding: [24, 24] });
    getGpx(r.file);
    try { history.replaceState(null, '', `#loop-${i + 1}`); } catch {}
    // keep the whole card, with its download button, on screen
    requestAnimationFrame(() => d.scrollIntoView({ block: 'nearest', behavior: 'smooth' }));
  };
  d.addEventListener('click', e => { if (!e.target.closest('a,button')) pick(); });
  d.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target === d) { e.preventDefault(); pick(); } });
  d.querySelector('[data-action=copy]').addEventListener('click', async e => {
    const b = e.currentTarget, text = await getGpx(r.file);
    try { await navigator.clipboard.writeText(text); flash(b, 'Copied', 'Copy GPX'); }
    catch { flash(b, 'Copy blocked by browser', 'Copy GPX'); }
  });
  d.querySelector('[data-action=download]').addEventListener('click', async e => {
    const b = e.currentTarget, text = await getGpx(r.file), ns = await dlReady;
    if (ns) {  // inside a Claude viewer: downloads go through its save prompt, and .gpx must be zipped
      try { await ns.save({ filename: r.file.replace(/\.gpx$/, '.zip'), data: zip([[r.file, text]]) }); flash(b, 'Saved', dlLabel); }
      catch (err) { if (!(err && err.code === 'declined')) flash(b, 'Download unavailable', dlLabel); }
      return;
    }
    // a blob link works on the hosted page, from a single file, and on phones
    const a = document.createElement('a'), url = URL.createObjectURL(new Blob([text], { type: 'application/gpx+xml' }));
    a.href = url; a.download = r.file; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  });
  pin.on('click', () => pick());
  list.appendChild(d); els[i] = d;
});
map.fitBounds(all, { padding: [20, 20] });

// ---- sorting (numbers stay fixed, so they keep matching the pins on the map) ----
let sortKey = 'gain_per_km', desc = true;
const sortSel = document.getElementById('sort');
function applySort() {
  const order = routes.map((r, i) => i).sort((a, b) => (routes[a][sortKey] - routes[b][sortKey]) * (desc ? -1 : 1));
  order.forEach(i => list.appendChild(els[i]));
  sortSel.value = `${sortKey},${desc ? 1 : 0}`;
  try { localStorage.setItem('hh-sort', JSON.stringify([sortKey, desc])); } catch {}
}
sortSel.addEventListener('change', () => { const [k, dsc] = sortSel.value.split(','); sortKey = k; desc = dsc === '1'; applySort(); });
try { const v = JSON.parse(localStorage.getItem('hh-sort'));
  if (v && routes[0] && routes[0][v[0]] !== undefined && [...sortSel.options].some(o => o.value === `${v[0]},${v[1] ? 1 : 0}`)) [sortKey, desc] = v; } catch {}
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
// the sun fill shows the part of each range that passes
function fill(input, from, to) {
  const f = input.parentNode.querySelector('.fill'), lo = +input.min, span = Math.max(+input.max - lo, 1);
  const at = v => `calc(11px + (100% - 22px) * ${(v - lo) / span})`;
  f.style.left = at(from); f.style.width = `calc((100% - 22px) * ${(to - from) / span})`;
}
function applyFilter() {
  if (F.kmin > F.kmax) [F.kmin, F.kmax] = [F.kmax, F.kmin];
  $('f-kmin').value = F.kmin; $('f-kmax').value = F.kmax; $('f-pav').value = F.pav;
  $('f-gain').value = F.gain; $('f-gpk').value = F.gpk;
  fill($('f-kmin'), F.kmin, F.kmax); fill($('f-pav'), 0, F.pav);
  fill($('f-gain'), F.gain, gainHi); fill($('f-gpk'), F.gpk, gpkHi);
  $('o-len').textContent = `${F.kmin}–${F.kmax} km`; $('o-pav').textContent = `${F.pav}%`;
  $('o-gain').textContent = `${F.gain} m`; $('o-gpk').textContent = `${F.gpk} m`;
  [...areaBox.children].forEach(b => b.setAttribute('aria-pressed', !F.off.includes(b.textContent)));
  let n = 0;
  layers.forEach((l, i) => {
    const ok = pass(l.r); l.visible = ok; els[i].hidden = !ok; if (ok) n++;
    if (ok) { if (!map.hasLayer(l.grp)) l.grp.addTo(map); if (!map.hasLayer(l.pin)) l.pin.addTo(map); }
    else { map.removeLayer(l.grp); map.removeLayer(l.pin); }
  });
  const active = (F.kmin !== def.kmin || F.kmax !== def.kmax) + (F.pav !== def.pav) + (F.gain > 0) + (F.gpk > 0) + (F.off.length > 0);
  $('f-n').hidden = !active; $('f-n').textContent = active;
  $('f-open').setAttribute('aria-label', active ? `Filters, ${active} active` : 'Filters');
  $('o-count').textContent = n === routes.length ? `${n} loops` : `${n} of ${routes.length} loops match`;
  $('f-done').textContent = `Show ${n} loop${n === 1 ? '' : 's'}`;
  $('empty').hidden = n > 0;
  try { localStorage.setItem('hh-filter', JSON.stringify(F)); } catch {}
}
[['f-kmin', 'kmin'], ['f-kmax', 'kmax'], ['f-pav', 'pav'], ['f-gain', 'gain'], ['f-gpk', 'gpk']]
  .forEach(([id, k]) => $(id).addEventListener('input', () => { F[k] = +$(id).value; applyFilter(); }));
const reset = () => { F = { ...def, off: [] }; applyFilter(); };
$('f-reset').addEventListener('click', reset);
$('e-reset').addEventListener('click', reset);
const setOpen = open => { $('flt').hidden = !open; $('f-open').setAttribute('aria-expanded', String(open)); };
$('f-open').addEventListener('click', () => setOpen($('flt').hidden));
$('f-done').addEventListener('click', () => {
  setOpen(false);
  const b = L.latLngBounds(); layers.forEach(l => { if (l.visible) b.extend(l.line.getBounds()); });
  if (b.isValid()) map.fitBounds(b, { padding: [20, 20] });
  $('f-open').focus();
});
applyFilter();
// a shared link (#loop-3) opens that loop, also when the filters would hide it
const fromHash = () => { const m = /^#loop-(\d+)$/.exec(location.hash), k = m && +m[1] - 1;
  if (m && picks[k]) { if (els[k].hidden) reset(); picks[k](); } };
window.addEventListener('hashchange', fromHash);
fromHash();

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
