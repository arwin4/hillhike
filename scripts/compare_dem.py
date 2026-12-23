"""Compare the worldwide terrain tiles (`terrarium`, what a phone can fetch anywhere) with
the national laser data the pipeline uses (AHN, NRW, EA), on squares of forest and hills.

Climbing is counted as route.py does (25 m smoothing, 1 m hysteresis) along ten straight
2 km transects per square, so the numbers say what a search on terrain tiles would
over- or under-count. Global models such as SRTM measure treetops, which shows up as a
positive bias and extra climbing in forests.

    python scripts/compare_dem.py            # all test squares
    python scripts/compare_dem.py Posbank    # one
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hillhike.dem import DEM, make_raster          # noqa: E402
from hillhike.geo import LocalProj                 # noqa: E402
from hillhike.route import hysteresis_gain, smooth  # noqa: E402

# name, lat, lon, reference source; forested where the warning matters most
SQUARES = [
    ("Posbank (NL, forest)", 52.030, 6.020, "ahn"),
    ("Hoog Soeren (NL, forest)", 52.215, 5.860, "ahn"),
    ("Amerongen (NL, forest)", 52.010, 5.430, "ahn"),
    ("Nijmegen hills (NL)", 51.805, 5.930, "ahn"),
    ("Reichswald (DE, forest)", 51.760, 6.080, "nrw"),
    ("Box Hill (England)", 51.251, -0.322, "ea"),
]


def transects(lat, lon, size=2000.0, n=10, step=5.0):
    proj = LocalProj(lat, lon)
    t = np.arange(-size / 2, size / 2 + step, step)
    for k in range(n):
        off = -size / 2 + size * (k + 0.5) / n
        horiz = k % 2 == 0
        x, y = (t, np.full_like(t, off)) if horiz else (np.full_like(t, off), t)
        yield proj.inv(x, y)


def gain(e):
    return hysteresis_gain(smooth(e, 5), 1.0)[0]


def main():
    only = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    cache = Path("cache_dem_check")
    print(f"{'square':28} {'ref':4} {'bias m':>7} {'MAE m':>6} {'climb ref':>9} {'climb tiles':>11} {'diff':>6}")
    for name, lat, lon, ref in SQUARES:
        if only not in name.lower():
            continue
        rows = []
        try:
            r = DEM([make_raster(ref, cache, res=5.0)])
            t = DEM([make_raster("terrarium", cache)])
            bbox = (lat - 0.012, lon - 0.02, lat + 0.012, lon + 0.02)
            r.ensure_bbox(bbox)
            t.ensure_bbox(bbox)
            for la, lo in transects(lat, lon):
                rows.append((r.sample(la, lo), t.sample(la, lo)))
        except Exception as ex:  # one unreachable service should not hide the others
            print(f"{name:28} {ref:4} failed: {ex}")
            continue
        a = np.concatenate([x for x, _ in rows])
        b = np.concatenate([y for _, y in rows])
        ok = np.isfinite(a) & np.isfinite(b)
        ga = sum(gain(x[np.isfinite(x)]) for x, _ in rows if np.isfinite(x).sum() > 10)
        gb = sum(gain(y[np.isfinite(y)]) for _, y in rows if np.isfinite(y).sum() > 10)
        print(f"{name:28} {ref:4} {np.mean(b[ok] - a[ok]):7.1f} {np.mean(np.abs(b[ok] - a[ok])):6.1f} "
              f"{ga:9.0f} {gb:11.0f} {(gb / max(ga, 1) - 1) * 100:+5.0f}%")


if __name__ == "__main__":
    main()
