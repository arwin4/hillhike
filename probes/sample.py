"""Sample known points through each new elevation provider (run in CI)."""
import sys
import traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hillhike.dem import make_raster  # noqa: E402

POINTS = {  # provider: (lat, lon, rough height in m, place)
    "ign": (48.7003, 2.0210, 160, "Chevreuse plateau"),
    "usgs18": (41.3126, -73.9888, 390, "Bear Mountain summit"),
    "hrdem": (43.3400, -79.9100, 100, "Niagara Escarpment, Hamilton"),
    "ga5m": (-37.8650, 145.3530, 600, "Mount Dandenong"),
}
for name, (lat, lon, want, place) in POINTS.items():
    try:
        r = make_raster(name, Path("/tmp/probe_cache"), res=5.0)
        v = float(r.sample([lat], [lon])[0])
        print(f"{name}: {v:.1f} m at {place} (expected about {want})")
    except Exception:
        print(f"{name}: FAILED"); traceback.print_exc(limit=3)
