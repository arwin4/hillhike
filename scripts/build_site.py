"""Build the hosted London overview page from its committed inputs.

The Mapbox token is read from HILLHIKE_MAPBOX_TOKEN at build time, so it is set in the
hosting service and never committed. Without it the page uses the built-in basemap.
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

SRC = ROOT / "site" / "london-src"
OUT = ROOT / "site" / "london"

if not os.environ.get("HILLHIKE_MAPBOX_TOKEN", "").strip():
    print("HILLHIKE_MAPBOX_TOKEN is not set: building without the Mapbox basemap")

routes = json.loads((SRC / "routes.js").read_text().split("=", 1)[1].rstrip().rstrip(";"))

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    shutil.copytree(SRC / "basemap", tmp / "basemap")
    (tmp / "gpx").mkdir()
    shutil.copy(SRC / "leaflet.js", tmp / "leaflet.js")
    index = tmp / "index.html"
    write_index(index, routes, {"title": "Hilly loops near London", "subtitle": ""})
    bundle_index(index)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(index, OUT / "index.html")
print(f"wrote {OUT / 'index.html'} ({len(routes)} routes)")
