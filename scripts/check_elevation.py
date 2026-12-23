"""Check the elevation store and the worldwide bare-earth model against the laser data.

For each test square: climbing along ten straight 2 km transects (25 m smoothing, 1 m
hysteresis, as route.py counts it), mean bias and mean absolute error, for
    store:<region>   heights read back from our store (should match the reference)
    gedtm30          worldwide bare-earth model, the fallback where no laser data is open
    glo30            Copernicus GLO-30, a surface model (treetops), as a baseline

    python scripts/check_elevation.py gelderland [--cache cache_elev]
"""
import argparse
import io
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hillhike import elevstore                       # noqa: E402
from hillhike.dem import DEM, make_raster            # noqa: E402
from hillhike.geo import LocalProj                   # noqa: E402
from hillhike.route import hysteresis_gain, smooth   # noqa: E402

SQUARES = [
    ("Posbank (NL, forest)", 52.030, 6.020, "ahn"),
    ("Hoog Soeren (NL, forest)", 52.215, 5.860, "ahn"),
    ("Amerongen (NL, forest)", 52.010, 5.430, "ahn"),
    ("Nijmegen hills (NL)", 51.805, 5.930, "ahn"),
    ("Reichswald (DE, forest)", 51.760, 6.080, "nrw"),
]


def transects(lat, lon, size=2000.0, n=10, step=5.0):
    proj = LocalProj(lat, lon)
    t = np.arange(-size / 2, size / 2 + step, step)
    for k in range(n):
        off = -size / 2 + size * (k + 0.5) / n
        x, y = (t, np.full_like(t, off)) if k % 2 == 0 else (np.full_like(t, off), t)
        yield proj.inv(x, y)


def climb(profiles):
    return sum(hysteresis_gain(smooth(p[np.isfinite(p)], 5), 1.0)[0]
               for p in profiles if np.isfinite(p).sum() > 10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("region")
    ap.add_argument("--cache", default="cache_elev")
    a = ap.parse_args()
    cache = Path(a.cache)
    print(f"{'square':26} {'source':16} {'bias m':>7} {'MAE m':>6} {'climb':>6} {'vs ref':>7}")
    for name, lat, lon, ref in SQUARES:
        bbox = (lat - 0.012, lon - 0.02, lat + 0.012, lon + 0.02)
        lines = list(transects(lat, lon))
        try:
            r = DEM([make_raster(ref, cache, res=5.0)])
            r.ensure_bbox(bbox)
            base = [r.sample(la, lo) for la, lo in lines]
        except Exception as ex:
            print(f"{name:26} {ref:16} failed: {ex}")
            continue
        g0 = climb(base)
        gap = 1 - np.isfinite(np.concatenate(base)).mean()
        print(f"{name:26} {ref + ' (ref)':16} {'':>7} {'':>6} {g0:6.0f}   no data {gap:.1%}")
        for src in (f"store:{a.region}", "gedtm30", "glo30"):
            try:
                d = DEM([make_raster(src, cache)])
                d.ensure_bbox(bbox)
                prof = [d.sample(la, lo) for la, lo in lines]
            except Exception as ex:
                print(f"{'':26} {src:16} failed: {ex}")
                continue
            x, y = np.concatenate(base), np.concatenate(prof)
            ok = np.isfinite(x) & np.isfinite(y)
            # climbing only where the reference has data, so filled gaps don't count
            g = climb([np.where(np.isfinite(b), p, np.nan) for b, p in zip(base, prof)])
            print(f"{'':26} {src:16} {np.mean(y[ok] - x[ok]):7.2f} {np.mean(np.abs(y[ok] - x[ok])):6.2f} "
                  f"{g:6.0f} {(g / max(g0, 1) - 1) * 100:+6.0f}%")
    sizes(cache / "elevation" / f"elevation-{a.region}.pmtiles")


def sizes(path, n=300):
    """PNG (as stored) against lossless WebP on a sample of tiles."""
    from pmtiles.reader import MmapSource, all_tiles
    if not path.exists():
        return
    with open(path, "rb") as f:
        tiles = [t for _, t in all_tiles(MmapSource(f))]
    pick = tiles[:: max(1, len(tiles) // n)]
    png = sum(len(t) for t in pick)
    webp = sum(len(elevstore.encode(elevstore.decode(t), "webp")) for t in pick)
    print(f"\n{len(tiles)} tiles; sample of {len(pick)}: PNG {png / len(pick) / 1024:.0f} KB/tile, "
          f"WebP lossless {webp / len(pick) / 1024:.0f} KB/tile ({webp / png:.0%} of PNG)")


if __name__ == "__main__":
    main()
