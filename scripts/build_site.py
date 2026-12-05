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

from hillhike.output import bundle_index, write_index  # noqa: E402

PAGES = {
    "london": "Hilly loops near London",
    "arnhem": "Hilly loops near Arnhem",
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
        write_index(index, routes, {"title": title, "subtitle": ""})
        bundle_index(index)
        out = ROOT / "site" / name
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy(index, out / "index.html")
    print(f"wrote {out / 'index.html'} ({len(routes)} routes)")
