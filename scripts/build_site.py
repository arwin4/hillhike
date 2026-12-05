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

from hillhike.output import bundle_index, font_css, write_index  # noqa: E402

LANDING = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Too Flat · hilly loops</title>
<style>
__FONT_CSS__
/* Too Flat, "Ink and sun". Deliberately plain for now; the landing page gets its own design later. */
:root{color-scheme:light;--bg:#F7F8FA;--surface:#FFFFFF;--line:#DFE2E6;--ink:#1E2B22;--ink2:#44484F;--sun:#E9A23B;--sunink:#A65F12}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/22px Klima,system-ui,-apple-system,"Segoe UI",sans-serif;min-height:100dvh;display:flex;flex-direction:column}
.brand{display:flex;align-items:center;gap:10px;height:64px;padding:0 20px;background:var(--surface);border-bottom:1px solid var(--line);font-size:20px;font-weight:700;color:var(--ink);text-decoration:none}
main{flex:1;width:100%;max-width:640px;margin:0 auto;padding:40px 20px 56px;display:flex;flex-direction:column;gap:20px}
h1{margin:0;font-size:32px;line-height:38px;font-weight:700;letter-spacing:-.015em}
p{margin:0;color:var(--ink2)}
ul{list-style:none;margin:8px 0 0;padding:0;display:flex;flex-direction:column;gap:12px}
.card{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:18px 20px;background:var(--surface);border:1px solid var(--line);border-radius:10px;color:var(--ink);text-decoration:none}
a.card:hover{border-color:var(--ink)}
.card b{display:block;font-size:19px;line-height:24px}
.card span{display:block;font-size:14px;line-height:19px;color:var(--ink2)}
.go{flex:none;min-height:40px;display:inline-flex;align-items:center;padding:8px 16px;border-radius:20px;background:var(--sun);color:var(--ink);font-weight:700}
.credit{font-size:13px;line-height:18px;color:var(--ink2)}
.soon{flex:none;font-size:14px;font-weight:700;color:var(--sunink)}
a:focus-visible{outline:3px solid var(--sun);outline-offset:2px}
</style></head><body>
<a class="brand" href="./"><svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true"><path d="M2 22 L10 10 L15 17 L19 12 L26 22 Z" fill="#1E2B22"></path><circle cx="21" cy="7" r="3" fill="#E9A23B"></circle></svg>Too Flat</a>
<main>
<h1>Hilly loops, planned from the map</h1>
<p>Loops over paths, never out and back, at most 10% on tarmac. Pick an area to browse its routes and download the GPX.</p>
<ul>
__CARDS__
</ul>
<p class="credit">Type: Klima by Matthew Hinders-Anderson, CC BY-NC-ND 4.0.</p>
</main>
</body></html>
"""


def write_landing(site, pages):
    """Root page linking each area that has been built. Areas not built yet show as coming soon,
    so no link leads to a missing page."""
    cards = []
    for name, title in pages.items():
        if (site / name / "index.html").exists():
            cards.append(f'<li><a class="card" href="{name}/"><div><b>{title}</b>'
                         f'<span>Routes and GPX</span></div><span class="go">Open</span></a></li>')
        else:
            cards.append(f'<li><div class="card" aria-disabled="true"><div><b>{title}</b>'
                         f'<span>Not built yet</span></div><span class="soon">Coming soon</span></div></li>')
    (site / "index.html").write_text(LANDING.replace("__FONT_CSS__", font_css()).replace("__CARDS__", "\n".join(cards)))
    print(f"wrote {site / 'index.html'}")


PAGES = {
    "london": "Hilly loops near London",
    "arnhem": "Hilly loops near Arnhem",
}
# the relief credit names the elevation data each city actually uses
RELIEF = {
    "london": "Environment Agency LIDAR, OS Terrain 50 © Crown copyright",
    "arnhem": "AHN, Geobasis NRW",
}

if not os.environ.get("HILLHIKE_MAPBOX_TOKEN", "").strip():
    print("HILLHIKE_MAPBOX_TOKEN is not set: building without the Mapbox basemap")

for name, title in PAGES.items():
    src = ROOT / "site" / f"{name}-src"
    if not (src / "routes.js").exists():
        print(f"skipping {name}: no inputs in {src}")
        continue
    routes = json.loads((src / "routes.js").read_text().split("=", 1)[1].rstrip().rstrip(";"))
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
        shutil.copy(index, out / "index.html")
    print(f"wrote {out / 'index.html'} ({len(routes)} routes)")

write_landing(ROOT / "site", PAGES)
