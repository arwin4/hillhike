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


# The wordmark, as in the map app (web/src/Logo.tsx): Anybody Black outlines (SIL OFL 1.1),
# "Flat" drawn extra wide and squashed flat.
LOGO = ('<svg viewBox="0.8 -20.2 155.8 20.4" height="20" aria-hidden="true" style="display:block">'
        '<path fill="#1E2B22" d="M5.45 0.0L11.82 0.0L11.82 -15.87L16.48 -15.87L16.48 -20.25L0.78 -20.25L0.78 -15.87L5.45 -15.87ZM26.49 0.13Q32.08 0.13 33.62 -2.41Q35.16 -4.95 35.16 -9.0Q35.16 -13.06 33.62 -15.56Q32.08 -18.06 26.49 -18.06Q20.93 -18.06 19.38 -15.56Q17.84 -13.06 17.84 -9.0Q17.84 -4.95 19.38 -2.41Q20.93 0.13 26.49 0.13ZM26.49 -4.19Q25.41 -4.19 24.77 -4.96Q24.12 -5.72 24.12 -8.98Q24.12 -12.25 24.77 -12.99Q25.41 -13.73 26.49 -13.73Q27.6 -13.73 28.24 -12.99Q28.88 -12.25 28.88 -8.98Q28.88 -5.72 28.24 -4.96Q27.6 -4.19 26.49 -4.19ZM45.06 0.13Q50.65 0.13 52.19 -2.41Q53.73 -4.95 53.73 -9.0Q53.73 -13.06 52.19 -15.56Q50.65 -18.06 45.06 -18.06Q39.5 -18.06 37.95 -15.56Q36.41 -13.06 36.41 -9.0Q36.41 -4.95 37.95 -2.41Q39.5 0.13 45.06 0.13ZM45.06 -4.19Q43.98 -4.19 43.34 -4.96Q42.69 -5.72 42.69 -8.98Q42.69 -12.25 43.34 -12.99Q43.98 -13.73 45.06 -13.73Q46.17 -13.73 46.81 -12.99Q47.45 -12.25 47.45 -8.98Q47.45 -5.72 46.81 -4.96Q46.17 -4.19 45.06 -4.19ZM60.89 -0.00L69.38 -0.00L73.14 -4.05L84.97 -4.05L86.68 -6.80L75.70 -6.80L77.29 -8.52L88.89 -8.52L90.26 -10.85L73.14 -10.85ZM88.61 -0.00L97.01 -0.00L100.36 -12.11L94.36 -12.11ZM112.56 -0.00L112.95 -0.00L113.33 -0.00L113.71 -0.00L114.08 -0.00L114.46 -0.00L114.83 -0.00L115.20 -0.00L115.56 -0.00L115.92 -0.00L116.27 -0.03L116.61 -0.08L116.94 -0.13L117.26 -0.18L117.58 -0.24L117.88 -0.29L118.18 -0.36L118.47 -0.42L118.74 -0.49L119.01 -0.56L119.26 -0.64L119.50 -0.71L119.73 -0.79L119.95 -0.87L120.16 -0.96L120.35 -1.05L120.53 -1.14L120.70 -1.23L120.85 -1.32L120.99 -1.41L121.12 -1.51L121.23 -1.61L121.32 -1.71L122.44 -0.00L129.88 -0.00L126.78 -6.21L126.60 -6.53L126.39 -6.83L126.14 -7.11L125.86 -7.37L125.55 -7.62L125.21 -7.85L124.83 -8.07L124.43 -8.28L123.99 -8.47L123.53 -8.65L123.04 -8.81L122.52 -8.96L121.98 -9.10L121.40 -9.23L120.80 -9.34L120.17 -9.44L119.51 -9.54L118.82 -9.61L118.11 -9.68L117.37 -9.73L116.59 -9.78L115.79 -9.81L114.96 -9.82L114.10 -9.83L113.72 -9.83L113.35 -9.82L112.97 -9.82L112.58 -9.81L112.19 -9.79L111.80 -9.78L111.41 -9.76L111.01 -9.74L110.61 -9.71L110.21 -9.69L109.82 -9.66L109.43 -9.63L109.04 -9.60L108.66 -9.56L108.28 -9.53L107.90 -9.49L107.53 -9.45L107.16 -9.41L106.81 -9.37L106.46 -9.32L106.13 -9.28L105.80 -9.23L105.49 -9.18L105.18 -9.13L104.89 -9.07L104.61 -9.02L104.35 -8.96L104.11 -8.91L103.89 -8.85L103.68 -8.79L103.50 -8.74L103.33 -8.68L109.60 -6.87L109.71 -6.92L109.82 -6.96L109.95 -7.00L110.10 -7.04L110.25 -7.08L110.42 -7.11L110.60 -7.15L110.79 -7.18L110.99 -7.22L111.19 -7.25L111.40 -7.28L111.62 -7.31L111.85 -7.34L112.08 -7.36L112.32 -7.38L112.57 -7.40L112.81 -7.42L113.06 -7.44L113.31 -7.45L113.56 -7.46L113.80 -7.47L114.05 -7.48L114.30 -7.48L114.54 -7.48L114.90 -7.48L115.25 -7.48L115.58 -7.47L115.90 -7.46L116.22 -7.44L116.51 -7.42L116.80 -7.40L117.08 -7.38L117.34 -7.35L117.59 -7.32L117.82 -7.29L118.04 -7.26L118.25 -7.22L118.44 -7.18L118.62 -7.14L118.79 -7.09L118.94 -7.05L119.07 -7.00L119.18 -6.94L119.28 -6.89L119.36 -6.83L119.42 -6.77L119.47 -6.71L119.50 -6.65L119.50 -6.63L112.66 -6.63L112.06 -6.63L111.47 -6.62L110.90 -6.61L110.35 -6.59L109.82 -6.56L109.30 -6.53L108.80 -6.49L108.32 -6.45L107.86 -6.40L107.41 -6.34L106.98 -6.28L106.57 -6.22L106.18 -6.14L105.80 -6.07L105.45 -5.99L105.11 -5.90L104.78 -5.80L104.47 -5.70L104.18 -5.59L103.91 -5.48L103.66 -5.36L103.42 -5.23L103.21 -5.10L103.01 -4.96L102.83 -4.81L102.67 -4.66L102.52 -4.50L102.40 -4.34L102.30 -4.16L102.21 -3.98L102.15 -3.79L102.10 -3.59L102.08 -3.39L102.08 -3.19L102.10 -3.00L102.14 -2.81L102.21 -2.62L102.30 -2.43L102.41 -2.25L102.55 -2.07L102.71 -1.90L102.89 -1.74L103.10 -1.58L103.33 -1.43L103.59 -1.28L103.87 -1.13L104.17 -1.00L104.50 -0.87L104.85 -0.74L105.22 -0.63L105.61 -0.52L106.02 -0.42L106.45 -0.32L106.91 -0.23L107.38 -0.15L107.88 -0.08L108.40 -0.01L108.94 -0.00L109.49 -0.00L110.07 -0.00L110.66 -0.00L111.28 -0.00L111.91 -0.00L112.56 -0.00ZM113.57 -3.01L113.35 -3.01L113.14 -3.01L112.94 -3.02L112.74 -3.02L112.54 -3.03L112.35 -3.04L112.17 -3.05L111.99 -3.06L111.81 -3.07L111.64 -3.09L111.48 -3.10L111.33 -3.12L111.18 -3.14L111.04 -3.16L110.91 -3.18L110.78 -3.20L110.66 -3.22L110.55 -3.25L110.45 -3.27L110.35 -3.30L110.26 -3.33L110.18 -3.36L110.10 -3.39L110.04 -3.42L109.98 -3.45L109.92 -3.48L109.88 -3.52L109.84 -3.56L109.82 -3.59L109.80 -3.63L109.78 -3.68L109.78 -3.72L109.78 -3.77L109.79 -3.81L109.81 -3.85L109.83 -3.89L109.86 -3.93L109.89 -3.97L109.94 -4.00L109.99 -4.04L110.04 -4.07L110.11 -4.10L110.18 -4.13L110.26 -4.15L110.34 -4.18L110.43 -4.20L110.53 -4.22L110.64 -4.24L110.75 -4.26L110.87 -4.28L111.00 -4.30L111.13 -4.31L111.28 -4.33L111.43 -4.34L111.59 -4.35L111.76 -4.36L111.94 -4.37L112.13 -4.38L112.32 -4.39L112.52 -4.39L112.73 -4.39L112.95 -4.40L113.18 -4.40L113.42 -4.40L119.99 -4.40L119.99 -4.38L119.87 -4.29L119.74 -4.20L119.59 -4.11L119.42 -4.03L119.23 -3.94L119.02 -3.86L118.80 -3.77L118.56 -3.69L118.31 -3.62L118.04 -3.54L117.77 -3.47L117.48 -3.41L117.19 -3.35L116.89 -3.29L116.57 -3.24L116.25 -3.19L115.92 -3.15L115.59 -3.11L115.25 -3.08L114.92 -3.05L114.58 -3.04L114.25 -3.02L113.91 -3.01L113.57 -3.01ZM148.70 -0.00L149.52 -0.00L150.33 -0.00L151.12 -0.00L151.91 -0.00L152.68 -0.00L153.39 -0.05L154.04 -0.15L154.66 -0.26L151.02 -3.59L150.70 -3.50L150.36 -3.41L150.01 -3.34L149.66 -3.28L149.29 -3.24L148.92 -3.20L148.54 -3.19L148.14 -3.18L147.78 -3.18L147.43 -3.20L147.09 -3.22L146.76 -3.25L146.44 -3.29L146.13 -3.35L145.83 -3.41L145.54 -3.48L145.27 -3.56L145.00 -3.66L144.75 -3.78L144.50 -3.92L144.26 -4.08L144.03 -4.26L143.81 -4.46L143.60 -4.67L141.21 -7.25L148.37 -7.25L145.56 -9.74L138.91 -9.74L137.22 -11.57L131.13 -11.57L132.46 -9.74L127.29 -9.74L128.71 -7.25L134.28 -7.25L137.02 -3.48L137.37 -3.05L137.80 -2.64L138.29 -2.25L138.85 -1.88L139.48 -1.55L140.18 -1.24L140.95 -0.96L141.79 -0.72L142.66 -0.50L143.55 -0.31L144.44 -0.15L145.33 -0.02L146.15 -0.00L146.98 -0.00L147.83 -0.00L148.70 -0.00Z"/></svg>')


def font_css():
    """@font-face rule for Bricolage Grotesque (variable weight, Latin), embedded as base64 so the
    page stays one file. SIL Open Font License, see static/fonts/OFL-bricolagegrotesque.txt."""
    from pathlib import Path as _P
    data = base64.b64encode((_P(__file__).parent / "static" / "fonts" / "bricolage-grotesque-latin.woff2").read_bytes()).decode()
    return ('@font-face{font-family:"Bricolage Grotesque";font-style:normal;font-weight:200 800;font-display:swap;'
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
   paper). Type: Bricolage Grotesque, as in the map app (web/). Touch targets 44px. Phone first. */
:root{--bg:#F4F1E9;--surface:#FFFFFF;--subtle:#EDE9DF;--line:#E2DCCF;--edge:#CBC3B3;--ink:#1E2B22;--ink2:#46463F;
  --mute:#5F5D55;--sun:#E9A23B;--sunink:#93520F;--suntint:#FCEFD9;--moss:#D6E6C5;--sky:#CFE2EA;--heather:#E7D7EA;--clay:#F2D8C2;
  --shadow:0 1px 2px rgba(30,43,34,.08);--lift:0 6px 18px rgba(30,43,34,.10);
  --font-text:"Bricolage Grotesque",system-ui,-apple-system,"Segoe UI",sans-serif;--font-display:var(--font-text);color-scheme:light}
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
