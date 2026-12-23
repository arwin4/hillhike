"""Find hilly areas automatically, so a new city needs a region and a home point, not a list.

The land is sampled on a coarse grid (250 m by default) from OS Terrain 50 in Great Britain
(no rate limits), or from the worldwide Terrain Tiles elsewhere (`detect_dem: terrarium:11`). Relief is the height range inside
a 2 km window; areas are where that relief is high on average over about 3 km. Peaks are picked
greedily, each one suppressing its neighbourhood, and kept only if a railway station is close
enough to act as the way in by train and the peak is within a day trip of home.

The output has the same shape as the hand-written hotspots in config.yaml, so the rest of the
pipeline (paths, starts, search, selection) does not need to know where they came from.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from .dem import make_raster

DEFAULTS = {
    "region": None,            # [south, west, north, east] in degrees: where to look
    "cell_m": 250,             # grid spacing of the search
    "window_m": 2000,          # the height range is taken inside this window
    "smooth_m": 3000,          # ...and averaged over this neighbourhood to give hill strength
    "min_relief_m": 90,        # hill strength needed to count as a hilly area
    "radius_km": 5,            # each area is a disc of this radius around its peak
    "suppress_km": 8,          # peaks closer than this to a chosen one are skipped
    "max_home_km": 65,         # straight-line limit from home (rail distance is not modelled)
    "station_within_km": 8,    # a railway station must be this close to the peak
    "max_count": 12,
    "dem": ["ea", "os50"],     # elevation for the search itself
    "detect_dem": "os50",      # elevation for finding the areas: os50 (GB) or terrarium:11 (anywhere, ~50 m)
    "sea_below_m": None,       # heights below this count as sea (terrarium has bathymetry)
}


def _h(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:8]


def _settings(cfg):
    a = {**DEFAULTS, **cfg.get("auto_hotspots", {})}
    return a


def stations(pbf_files, bbox, cache_dir):
    """Railway stations and halts inside bbox, read from the map extracts (cached)."""
    south, west, north, east = bbox
    cache = Path(cache_dir) / f"stations_{_h([bbox, [Path(p).name for p in pbf_files]])}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    import osmium
    from .pbf import _is_train_station

    found = {}
    for path in pbf_files:
        fp = osmium.FileProcessor(str(path)).with_filter(osmium.filter.KeyFilter("railway"))
        for o in fp:
            if not o.is_node():
                continue
            tags = dict(o.tags)
            lat, lon = o.location.lat, o.location.lon
            if not (south <= lat <= north and west <= lon <= east):
                continue
            if _is_train_station(tags):
                found[o.id] = {"lat": lat, "lon": lon, "name": tags.get("name", "station")}
    out = list(found.values())
    cache.write_text(json.dumps(out))
    return out


def elevation_grid(bbox, cache_dir, cell_m, source="os50", sea_below_m=None):
    """Land heights on a regular lat/lon grid, row 0 at the south edge. Sea is NaN."""
    south, west, north, east = bbox
    lat0 = (south + north) / 2
    dlat = cell_m / 110574.0
    dlon = cell_m / (111320.0 * math.cos(math.radians(lat0)))
    lats = np.arange(south, north, dlat)
    lons = np.arange(west, east, dlon)
    raster = make_raster(source, Path(cache_dir), res=50.0)
    raster.ensure_bbox(bbox)
    lon2, lat2 = np.meshgrid(lons, lats)
    z = raster.sample(lat2.ravel(), lon2.ravel()).reshape(lat2.shape)
    if sea_below_m is not None:
        z[z < sea_below_m] = np.nan
    return lats, lons, z


def hill_strength(z, cell_m, window_m, smooth_m):
    """Mean height range over a neighbourhood. Sea counts as sea level, so coasts stay low."""
    filled = np.where(np.isnan(z), 0.0, z)
    size = max(3, int(round(window_m / cell_m))) | 1
    relief = ndimage.maximum_filter(filled, size=size) - ndimage.minimum_filter(filled, size=size)
    smooth = max(3, int(round(smooth_m / cell_m))) | 1
    return ndimage.uniform_filter(relief, size=smooth, mode="nearest")


def pick_peaks(strength, eligible, cell_km, radius_km, suppress_km, threshold, max_count):
    """Greedy peak picking: the strongest eligible cell, then skip its neighbourhood."""
    s = np.where(eligible & (strength >= threshold), strength, -np.inf)
    yy, xx = np.indices(s.shape)
    picks = []
    while len(picks) < max_count:
        k = int(np.argmax(s))
        if not np.isfinite(s.flat[k]):
            break
        i, j = divmod(k, s.shape[1])
        picks.append((i, j, float(strength[i, j])))
        d = np.hypot((yy - i) * cell_km, (xx - j) * cell_km)
        s[d < suppress_km] = -np.inf
    return picks


def detect(cfg, base, cache_dir):
    """Returns (hotspots, info). Hotspots are dicts like those in config.yaml."""
    a = _settings(cfg)
    if not a["region"]:
        raise ValueError("auto_hotspots needs a region: [south, west, north, east]")
    bbox = tuple(a["region"])
    home = cfg["home"]
    files = [Path(base) / f for f in cfg.get("pbf_files", [])]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        print(f"  note: no map extract for {', '.join(missing)}; stations there are not seen")
    files = [f for f in files if f.exists()]
    st = stations(files, bbox, cache_dir) if files else []
    if not st:
        raise RuntimeError("no railway stations in the region; check pbf_files")

    lats, lons, z = elevation_grid(bbox, cache_dir, a["cell_m"], a["detect_dem"], a["sea_below_m"])
    strength = hill_strength(z, a["cell_m"], a["window_m"], a["smooth_m"])
    cell_km = a["cell_m"] / 1000.0

    lat0 = (bbox[0] + bbox[2]) / 2
    kx = 111.32 * math.cos(math.radians(lat0))

    def xy(la, lo):
        return np.column_stack([np.asarray(lo) * kx, np.asarray(la) * 110.574])

    tree = cKDTree(xy([s["lat"] for s in st], [s["lon"] for s in st]))
    # areas are named after the nearest station that has a name (some stops have none)
    named = [s for s in st if s["name"] != "station"] or st
    name_tree = cKDTree(xy([s["lat"] for s in named], [s["lon"] for s in named]))
    lat_g, lon_g = np.meshgrid(lats, lons, indexing="ij")
    st_km, st_idx = tree.query(xy(lat_g.ravel(), lon_g.ravel()))
    st_km = st_km.reshape(lat_g.shape)
    st_idx = st_idx.reshape(lat_g.shape)
    home_km = np.hypot((lon_g - home["lon"]) * kx, (lat_g - home["lat"]) * 110.574)
    land = ~np.isnan(z)
    eligible = (land & (st_km <= a["station_within_km"]) & (home_km <= a["max_home_km"]))

    picks = pick_peaks(strength, eligible, cell_km, a["radius_km"], a["suppress_km"],
                       a["min_relief_m"], a["max_count"])
    hotspots, names = [], {}
    for i, j, s in picks:
        lat, lon = float(lat_g[i, j]), float(lon_g[i, j])
        station = named[int(name_tree.query(xy([lat], [lon]))[1][0])]["name"]
        names[station] = names.get(station, 0) + 1
        suffix = f" {names[station]}" if names[station] > 1 else ""
        hotspots.append({
            "name": f"Hills near {station}{suffix}",
            "lat": round(lat, 4), "lon": round(lon, 4),
            "r_km": a["radius_km"], "dem": a["dem"], "max_drive_min": None,
            "relief_m": round(s), "station_km": round(float(st_km[i, j]), 1),
            "home_km": round(float(home_km[i, j]), 1),
        })
    info = {"grid": [len(lats), len(lons)], "land_cells": int(land.sum()),
            "eligible_cells": int(eligible.sum()), "stations": len(st)}
    return hotspots, info


def auto_hotspots(cfg, base, cache_dir):
    """Hotspots for the profile's auto_hotspots section, cached per settings."""
    a = {k: v for k, v in _settings(cfg).items() if k != "reference"}   # checks do not change the areas
    key = _h([a, cfg["home"], cfg.get("pbf_files", []), 2])   # 2: named after named stations
    cache = Path(cache_dir) / f"auto_hotspots_{key}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    hot, info = detect(cfg, base, cache_dir)
    print(f"  auto areas: {len(hot)} from {info['eligible_cells']} eligible cells, "
          f"{info['stations']} stations")
    cache.write_text(json.dumps(hot, indent=1))
    return hot


def check(hotspots, reference):
    """For each hand-picked reference area, the nearest detected area and whether the
    reference centre lies inside its disc. Returns a list of (name, km, found)."""
    rows = []
    for ref in reference:
        best = min(hotspots, key=lambda h: _km(h, ref), default=None)
        if best is None:
            rows.append((ref["name"], None, False))
            continue
        d = _km(best, ref)
        rows.append((ref["name"], d, d <= best["r_km"]))
    return rows


def _km(a, b):
    kx = 111.32 * math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    return math.hypot((a["lon"] - b["lon"]) * kx, (a["lat"] - b["lat"]) * 110.574)
