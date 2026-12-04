"""Self-contained background map: relief + land cover image, path network, place names.

For each area with chosen routes this writes, next to index.html:
  basemap/<key>.jpg  hillshaded land-cover image (Leaflet image overlay)
  basemap/<key>.js   path network and place names, loaded on demand
Everything loads from the page's own folder, so it works from disk and inside
viewers that block outside map tiles.
"""
import json
import math
from pathlib import Path

import numpy as np
import osmium
from PIL import Image, ImageDraw

COVER = {  # land-cover class -> RGB (light, before hillshading)
    "farm": (240, 236, 222),
    "grass": (222, 236, 200),
    "heath": (230, 214, 222),
    "forest": (176, 208, 160),
    "built": (222, 218, 214),
    "water": (166, 200, 228),
}
ORDER = ["grass", "farm", "heath", "built", "forest", "water"]  # later classes paint on top


def cover_class(tags):
    lu, nat = tags.get("landuse"), tags.get("natural")
    if nat == "water" or lu in ("reservoir", "basin") or tags.get("water"):
        return "water"
    if lu == "forest" or nat in ("wood", "scrub"):
        return "forest"
    if nat in ("heath",) or lu == "heath":
        return "heath"
    if lu in ("residential", "industrial", "commercial", "retail"):
        return "built"
    if lu in ("grass", "meadow", "recreation_ground") or nat in ("grassland",):
        return "grass"
    if lu in ("farmland", "orchard", "farmyard"):
        return "farm"
    return None


def extract_cover(pbf_files, bounds, cache_file):
    """bounds: {key: (s, w, n, e)}. Returns {key: {class: [[outer, inner...], ...]}}."""
    cache_file = Path(cache_file)
    if cache_file.exists():
        cached = json.loads(cache_file.read_text())
        if set(bounds) <= set(cached):
            return cached
    out = {k: {c: [] for c in COVER} for k in bounds}
    for path in pbf_files:
        fp = (osmium.FileProcessor(str(path)).with_areas()
              .with_filter(osmium.filter.EntityFilter(osmium.osm.AREA))
              .with_filter(osmium.filter.KeyFilter("landuse", "natural", "water")))
        for a in fp:
            cls = cover_class(dict(a.tags))
            if cls is None:
                continue
            try:
                for outer in a.outer_rings():
                    ring = [(n.lat, n.lon) for n in outer]
                    la = [p[0] for p in ring]
                    lo = [p[1] for p in ring]
                    for k, (s, w, n, e) in bounds.items():
                        if max(la) < s or min(la) > n or max(lo) < w or min(lo) > e:
                            continue
                        inners = [[(m.lat, m.lon) for m in inner] for inner in a.inner_rings(outer)]
                        out[k][cls].append([ring] + inners)
            except osmium.InvalidLocationError:
                continue
    cache_file.write_text(json.dumps(out))
    return out


def render_image(key, bounds, dem, cover, out_path, px_m=8.0):
    s, w, n, e = bounds
    lat0 = (s + n) / 2
    h_m = (n - s) * 110574.0
    w_m = (e - w) * 111320.0 * math.cos(math.radians(lat0))
    W, H = int(w_m / px_m), int(h_m / px_m)
    lats = np.linspace(n, s, H)
    lons = np.linspace(w, e, W)
    LO, LA = np.meshgrid(lons, lats)
    z = np.asarray(dem.sample(LA.ravel(), LO.ravel()), dtype=float).reshape(H, W)
    if np.isnan(z).all():
        z = np.zeros_like(z)
    z = np.where(np.isnan(z), np.nanmedian(z), z)
    # land cover
    img = Image.new("RGB", (W, H), COVER["farm"])
    draw = ImageDraw.Draw(img)

    def px(ring):
        return [((lo - w) / (e - w) * W, (n - la) / (n - s) * H) for la, lo in ring]

    for cls in ORDER:
        for poly in cover.get(cls, []):
            if len(poly[0]) < 3:
                continue
            draw.polygon(px(poly[0]), fill=COVER[cls])
            for inner in poly[1:]:
                if len(inner) >= 3:
                    draw.polygon(px(inner), fill=COVER["farm"] if cls != "water" else COVER["grass"])
    base = np.asarray(img, dtype=float) / 255.0
    # hillshade (exaggerated: Dutch hills are low)
    gy, gx = np.gradient(z, px_m)
    zf = 3.0
    slope = np.arctan(zf * np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(45)
    shade = (math.sin(alt) * np.cos(slope)
             + math.cos(alt) * np.sin(slope) * np.cos(az - aspect))
    shade = np.clip(shade, 0, 1)
    flat = math.sin(alt)
    # neutral on flat ground, darker on shaded slopes, lighter on lit ones
    rel = np.clip(0.55 + 0.45 * shade / flat, 0.35, 1.25)[..., None]
    # gentle hypsometric tint so high ground reads at a glance
    lo_z, hi_z = np.percentile(z, 2), np.percentile(z, 98)
    t = np.clip((z - lo_z) / max(hi_z - lo_z, 1.0), 0, 1)[..., None]
    tint = np.array([1.0, 0.97, 0.90]) * t + np.array([1.0, 1.0, 1.0]) * (1 - t)
    rgb = np.clip(base * rel * tint, 0, 1)
    Image.fromarray((rgb * 255).astype(np.uint8)).save(out_path, quality=78, optimize=True)
    return {"z_lo": float(lo_z), "z_hi": float(hi_z)}


def _simplify(pts, tol):
    """Douglas-Peucker on (N,2) metric coordinates; returns kept indices."""
    if len(pts) < 3:
        return list(range(len(pts)))
    keep = [0, len(pts) - 1]
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        a, b = pts[i], pts[j]
        ab = b - a
        L = np.hypot(*ab) or 1e-9
        seg = pts[i + 1:j]
        if not len(seg):
            continue
        d = np.abs(ab[0] * (seg[:, 1] - a[1]) - ab[1] * (seg[:, 0] - a[0])) / L
        k = int(np.argmax(d))
        if d[k] > tol:
            m = i + 1 + k
            keep.append(m)
            stack += [(i, m), (m, j)]
    return sorted(keep)


def path_layer(net, bounds):
    s, w, n, e = bounds
    unpaved, paved = [], []
    for k, xy in enumerate(net.exy):
        lat, lon = net.proj.inv(xy[:, 0], xy[:, 1])
        if lat.max() < s or lat.min() > n or lon.max() < w or lon.min() > e:
            continue
        idx = _simplify(xy, 3.0)
        line = [v for i in idx for v in (round(float(lat[i]), 5), round(float(lon[i]), 5))]
        (paved if net.epaved[k] else unpaved).append(line)
    return {"u": unpaved, "p": paved}


def write_area_js(path, key, bounds, paths, places, meta):
    s, w, n, e = bounds
    pl = [[p["name"], round(p["lat"], 5), round(p["lon"], 5), p["place"]]
          for p in places if s <= p["lat"] <= n and w <= p["lon"] <= e
          and p["place"] in ("town", "village", "hamlet", "suburb")]
    data = {"key": key, "bounds": [[s, w], [n, e]], "paths": paths, "places": pl, **meta}
    path.write_text(f"window.HH_AREA({json.dumps(data, separators=(',', ':'))});\n")
