"""Build the hosted overview pages from their committed, token-free inputs.

Each site/<name>-src folder holds routes.js, leaflet.js, basemap/ and gpx/ from one area's
output. The Mapbox token is read from HILLHIKE_MAPBOX_TOKEN here, at build time, so it is
set in the hosting service and never committed. Without it the page uses the built-in basemap.
Run from the repository root: python3 scripts/build_site.py
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hillhike.output import LOGO, bundle_index, font_css, write_index  # noqa: E402

LANDING = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#FFFFFF">
<title>Too Flat · hilly loops</title>
<meta name="description" content="Hilly day hikes found by computer: loops over paths, never out and back, at most 10% on tarmac, with GPX downloads.">
<style>
__FONT_CSS__
/* Too Flat, "Ink and sun" (docs/site/BRIEF.md) */
:root{color-scheme:light;--bg:#F7F8FA;--surface:#FFFFFF;--line:#DFE2E6;--edge:#C8CCD2;--ink:#1E2B22;--ink2:#44484F;--mute:#5E6268;--sun:#E9A23B;--sunink:#93520F;--suntint:#FCEFD9}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/23px "Bricolage Grotesque",system-ui,-apple-system,"Segoe UI",sans-serif;min-height:100dvh;display:flex;flex-direction:column}
.top{display:flex;align-items:center;height:56px;padding:0 20px;background:var(--surface);border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:8px;min-height:44px;font-size:18px;font-weight:700;letter-spacing:-.01em;color:var(--ink);text-decoration:none}
.hero{background:var(--surface);border-bottom:1px solid var(--line);overflow:hidden}
.hero div{max-width:720px;margin:0 auto;padding:40px 20px 0}
h1{margin:0;font-size:36px;line-height:42px;font-weight:700;letter-spacing:-.02em;max-width:15ch}
.hero p{margin:14px 0 0;max-width:52ch;color:var(--ink2);font-size:17px;line-height:25px}
.hills{display:block;width:100%;height:72px;margin-top:28px}
main{flex:1;width:100%;max-width:720px;margin:0 auto;padding:28px 20px 48px;display:flex;flex-direction:column;gap:14px}
h2{margin:0;font-size:20px;line-height:26px}
ul{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.card{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:18px 20px;background:var(--surface);border:1px solid var(--line);border-radius:10px;box-shadow:0 1px 2px rgba(30,43,34,.08);color:var(--ink);text-decoration:none}
a.card:hover{border-color:var(--sun)}
.card b{display:block;font-size:19px;line-height:24px}
.card .meta{display:block;margin-top:2px;font-size:14px;line-height:19px;color:var(--ink2)}
.go{flex:none;min-height:44px;display:inline-flex;align-items:center;padding:0 18px;border-radius:20px;background:var(--sun);color:var(--ink);font-weight:700}
.soon{flex:none;font-size:14px;font-weight:700;color:var(--sunink)}
.credit{margin-top:12px;font-size:13px;line-height:18px;color:var(--mute)}
:focus-visible{outline:3px solid var(--sun);outline-offset:2px}
@media(max-width:480px){h1{font-size:30px;line-height:36px}.hero div{padding-top:28px}.card{padding:16px}}
</style></head><body>
<header class="top"><a class="brand" href="./" aria-label="Too Flat">__LOGO__</a></header>
<section class="hero"><div>
<h1>The hilliest day hikes, found for you</h1>
</div>
<svg class="hills" viewBox="0 0 720 72" preserveAspectRatio="none" aria-hidden="true"><circle cx="560" cy="22" r="10" fill="#E9A23B"></circle><path d="M0 72 L0 60 L90 34 L150 50 L250 12 L330 44 L400 30 L470 52 L560 40 L640 58 L720 48 L720 72 Z" fill="#1E2B22"></path></svg>
</section>
<main>
<h2>Pick an area</h2>
<ul>
__CARDS__
</ul>
<p class="credit">Elevation from Environment Agency LIDAR and OS Terrain 50 (© Crown copyright), AHN and Geobasis NRW. Paths from OpenStreetMap.</p>
</main>
</body></html>
"""


def write_landing(site, pages, stats):
    """Root page linking each area that has been built. Areas not built yet show as coming soon,
    so no link leads to a missing page."""
    cards = []
    for name, title in pages.items():
        st = stats.get(name)
        if st and (site / name / "offline.html").exists():
            meta = (f"{st['n']} loops · {st['kmin']}–{st['kmax']} km · up to {st['gain']} m of climbing")
            cards.append(f'<li><a class="card" href="{name}/offline.html"><div><b>{title}</b>'
                         f'<span class="meta">{meta}</span></div><span class="go">Open</span></a></li>')
        else:
            cards.append(f'<li><div class="card" aria-disabled="true"><div><b>{title}</b>'
                         f'<span class="meta">Not built yet</span></div><span class="soon">Coming soon</span></div></li>')
    (site / "index.html").write_text(LANDING.replace("__FONT_CSS__", font_css()).replace("__LOGO__", LOGO).replace("__CARDS__", "\n".join(cards)))
    print(f"wrote {site / 'index.html'}")


PAGES = {
    "london": "Hilly loops near London",
    "arnhem": "Hilly loops near Arnhem",
    "cologne": "Hilly loops near Cologne",
    "ruhr": "Hilly loops near the Ruhr",
    "birmingham": "Hilly loops near Birmingham",
    "randstad": "Hilly loops near the Randstad",
    "paris": "Hilly loops near Paris",
    "newyork": "Hilly loops near New York",
    "toronto": "Hilly loops near Toronto",
    "washington": "Hilly loops near Washington, DC",
    "boston": "Hilly loops near Boston",
    "philadelphia": "Hilly loops near Philadelphia",
    "brussels": "Hilly loops near Brussels",
    "montreal": "Hilly loops near Montreal",
    "melbourne": "Hilly loops near Melbourne",
}
# the relief credit names the elevation data each city actually uses
RELIEF = {
    "london": "Environment Agency LIDAR (via Mapterhorn), OS Terrain 50 © Crown copyright",
    "arnhem": "AHN, Geobasis NRW",
    "cologne": "Geobasis NRW",
    "ruhr": "Geobasis NRW",
    "birmingham": "Environment Agency LIDAR (via Mapterhorn), OS Terrain 50 © Crown copyright",
    "randstad": "AHN",
    "paris": "IGN RGE ALTI",
    "newyork": "USGS 3DEP",
    "toronto": "NRCan HRDEM",
    "washington": "USGS 3DEP via Mapterhorn",
    "boston": "USGS 3DEP via Mapterhorn",
    "philadelphia": "USGS 3DEP via Mapterhorn",
    "brussels": "Digitaal Vlaanderen, SPW (Wallonia) via Mapterhorn",
    "montreal": "NRCan HRDEM via Mapterhorn",
    "melbourne": "GEDTM30 (OpenGeoHub, CC BY 4.0), 30 m bare earth",
}

stats = {}
if not os.environ.get("HILLHIKE_MAPBOX_TOKEN", "").strip():
    print("HILLHIKE_MAPBOX_TOKEN is not set: building without the Mapbox basemap")

for name, title in PAGES.items():
    src = ROOT / "site" / f"{name}-src"
    if not (src / "routes.js").exists():
        print(f"skipping {name}: no inputs in {src}")
        continue
    routes = json.loads((src / "routes.js").read_text().split("=", 1)[1].rstrip().rstrip(";"))
    stats[name] = {"n": len(routes), "kmin": round(min(r["km"] for r in routes)),
                   "kmax": round(max(r["km"] for r in routes)), "gain": round(max(r["gain"] for r in routes))}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(src / "basemap", tmp / "basemap")
        shutil.copytree(src / "gpx", tmp / "gpx") if (src / "gpx").exists() else (tmp / "gpx").mkdir()
        shutil.copy(src / "leaflet.js", tmp / "leaflet.js")
        index = tmp / "index.html"
        write_index(index, routes, {"title": title, "subtitle": "", "relief_source": RELIEF[name]})
        bundle_index(index)
        out = ROOT / "site" / name
        out.mkdir(parents=True, exist_ok=True)
        # the one-file page that works offline; /<area>/ itself sends visitors to the map app
        shutil.copy(index, out / "offline.html")
        shutil.copy(index, out / "index.html")  # replaced by a redirect once the app is built
    print(f"wrote {out / 'offline.html'} ({len(routes)} routes)")

write_landing(ROOT / "site", PAGES, stats)


REDIRECT = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Too Flat</title>
<script>
var m = location.hash.match(/^#loop-(\\d+)$/);
location.replace("/?" + (m ? "loop=__AREA__-" + m[1] : "area=__AREA__"));
</script>
<meta http-equiv="refresh" content="0; url=/?area=__AREA__">
</head><body><p>The loops are on the <a href="/?area=__AREA__">map</a>.
A version that works offline is <a href="offline.html">here</a>.</p></body></html>
"""


def build_app(site):
    """The map app (web/) becomes the site's home page. Its data comes from the same inputs.
    If Node isn't available the plain landing page above stays, so a deploy never breaks on it."""
    import subprocess
    web = ROOT / "web"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "export_web_data.py")], check=True)
    try:
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=web, check=True)
        subprocess.run(["npm", "run", "build"], cwd=web, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"web app not built ({e}); keeping the plain landing page")
        return
    for p in (web / "dist").iterdir():
        dest = site / p.name
        if p.is_dir():
            shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(p, dest)
        else:
            shutil.copy(p, dest)
    # The map app replaces the area pages (Arwin, 23 Dec: a selected loop lives on the big map).
    # Links already shared, /<area>/ and /<area>/#loop-N, land on the same loop in the app.
    for name in PAGES:
        if (site / name / "offline.html").exists():
            (site / name / "index.html").write_text(REDIRECT.replace("__AREA__", name))
    print(f"wrote the map app into {site}")


if "--no-app" not in sys.argv:
    build_app(ROOT / "site")
