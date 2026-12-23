"""Compare each new elevation provider with the Terrain Tiles at a few points (run in CI)."""
import sys
import traceback
from pathlib import Path
import numpy as np
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hillhike.dem import make_raster, PROVIDERS  # noqa: E402

AREAS = {  # provider: centre of a hilly area
    "ign": (48.700, 2.030),
    "usgs18": (41.310, -73.990),
    "hrdem": (43.340, -79.910),
    "ga5m": (-37.860, 145.350),
}
terr = make_raster("terrarium", Path("/tmp/probe_cache"))
for name, (lat0, lon0) in AREAS.items():
    lat = lat0 + np.array([0, .01, -.01, .02, -.02, .005])
    lon = lon0 + np.array([0, .01, -.01, -.02, .02, .015])
    t = terr.sample(lat, lon)
    try:
        r = make_raster(name, Path("/tmp/probe_cache"), res=5.0)
        v = r.sample(lat, lon)
        print(f"{name}: {np.round(v, 1).tolist()}\n   terrarium {np.round(t, 1).tolist()}")
        a = r._tile(*next(iter(r.tiles))) if r.tiles else None
        if a is not None:
            print(f"   tile shape {a.shape} min {np.nanmin(a):.1f} max {np.nanmax(a):.1f} nan {np.isnan(a).mean():.2f}")
    except Exception:
        print(f"{name}: FAILED"); traceback.print_exc(limit=4)

for url in ["https://datacube.services.geo.ca/ows/elevation?service=WCS&request=GetCapabilities&version=2.0.1",
            "https://datacube.services.geo.ca/ows/elevation/?service=WCS&request=GetCapabilities&version=2.0.1"]:
    r = requests.get(url, timeout=60)
    print(url, r.status_code, r.url)
    import re
    print("  ids:", re.findall(r"CoverageId>([^<]+)<", r.text)[:20])
r = requests.get(PROVIDERS["ga5m"]["url"], params={"service": "WCS", "version": "2.0.1",
                 "request": "DescribeCoverage", "coverageId": "Coverage1"}, timeout=60)
print("ga describe:", r.text[:1500])
