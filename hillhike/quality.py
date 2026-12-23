"""How nice a loop is to walk, apart from how hilly it is: a trial "quality" score.

Steepness and length stay out on purpose (people want different amounts of both; the
filters cover them), so an easy loop can rank first. The parts are chosen to be measured
the same way everywhere, so a well-mapped area does not win just for being well mapped:

  nature    ESA WorldCover 10 m land cover within 25 m of the loop (woods, heath, water
            score high; farmland lower; built-up nothing).
  views     the share of the loop where the land falls away at least VIEW_DROP_M within
            0.8-3 km (Copernicus 30 m surface model against the loop's bare-earth height).
  quiet     the share of the loop not beside built-up land (WorldCover), which also
            catches main roads and villages.
  surface   the loop's own paved share.
  once      little walking alongside or beside an earlier part of the loop.
  winding   few long straight stretches (dull), forgiven by half where there is a view.
  extras    OpenStreetMap viewpoints, peaks, observation towers, ruins and castles on the
            way: a small capped bonus that never costs a loop points when missing.

Both rasters are cloud-optimised GeoTIFFs on public S3 buckets, read by window.
WorldCover: CC BY 4.0 (ESA WorldCover project 2021). Copernicus GLO-30: free licence,
attribution "produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus
Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA".
"""
import math
import os

import numpy as np

R = 6371000.0
STEP_M = 25.0          # loop sampled every 25 m for land cover
VIEW_STEP_M = 100.0    # ...and every 100 m for views
VIEW_RAYS = 36
VIEW_DROP_M = 30.0     # a point "has a view" where the land falls away by this much
STRAIGHT_TOL_M = 15.0  # a "straight" stretch never strays further than this from its chord
STRAIGHT_MIN_M = 500.0 # ...and is at least this long

# WorldCover classes: 10 tree, 20 shrub, 30 grass, 40 crop, 50 built-up, 60 bare,
# 70 snow, 80 water, 90 wetland, 95 mangrove, 100 moss/lichen.
NATURE = {10: 1.0, 20: 1.0, 30: 0.6, 40: 0.3, 50: 0.0, 60: 0.8, 70: 0.8, 80: 1.0,
          90: 1.0, 95: 1.0, 100: 1.0}
OPEN_NATURE = (20, 60, 90, 100)   # heath, sand, wetland, moss: what breaks up woods

# Weights of the parts in a 0-100 score.
# Views follow hills (rho 0.6-0.7 with climbing per km when they weigh 25 and count up to 40%
# of the loop). A moderate lean is wanted but an easy loop must be able to win: counted up to
# 30% and weighing 20, rho is about 0.4 (Arnhem and London).
WEIGHTS = {"nature": 30, "views": 20, "quiet": 15, "surface": 10, "once": 10, "winding": 10,
           "extras": 5}
EXTRAS_CAP = 2
# a kind counts once (ten unnamed viewpoints are still "a viewpoint"); minor finds a third each
EXTRA_WEIGHT = {"viewpoint": 1.0, "lookout tower": 1.0, "ruins": 1.0, "castle": 1.0,
                "fort": 1.0, "waterfall": 1.0}

WC_URL = ("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
          "ESA_WorldCover_10m_2021_v200_{ns}{lat:02d}{ew}{lon:03d}_Map.tif")
DSM_URL = ("https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{ns}{lat:02d}_00_"
           "{ew}{lon:03d}_00_DEM/Copernicus_DSM_COG_10_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM.tif")


def _tile_name(url, lat, lon):
    return url.format(ns="N" if lat >= 0 else "S", lat=abs(lat),
                      ew="E" if lon >= 0 else "W", lon=abs(lon))


def read_mosaic(url, tile_deg, bbox):
    """Raster covering bbox (s, w, n, e) from a grid of tile_deg-degree tiles.
    Returns (array, (west, north, dx, dy)) with rows going south. Missing tiles (sea) are 0."""
    import rasterio
    from rasterio.windows import from_bounds
    os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt")
    s, w, n, e = bbox
    lats = range(int(math.floor(s / tile_deg) * tile_deg), int(math.ceil(n / tile_deg) * tile_deg), tile_deg)
    lons = range(int(math.floor(w / tile_deg) * tile_deg), int(math.ceil(e / tile_deg) * tile_deg), tile_deg)
    out, geo = None, None
    for la in lats:
        for lo in lons:
            try:
                src = rasterio.open("/vsicurl/" + _tile_name(url, la, lo))
            except rasterio.errors.RasterioIOError:
                continue
            with src:
                dx, dy = src.res
                if out is None:
                    west = math.floor(w / dx) * dx
                    north = math.ceil(n / dy) * dy
                    cols = int(math.ceil((e - west) / dx))
                    rows = int(math.ceil((north - s) / dy))
                    out = np.zeros((rows, cols), dtype=src.dtypes[0])
                    geo = (west, north, dx, dy)
                ts, tw, tn, te = max(s, la), max(w, lo), min(n, la + tile_deg), min(e, lo + tile_deg)
                if ts >= tn or tw >= te:
                    continue
                # snap the piece to the shared pixel grid
                c0 = int(round((tw - geo[0]) / dx)); c1 = int(round((te - geo[0]) / dx))
                r0 = int(round((geo[1] - tn) / dy)); r1 = int(round((geo[1] - ts) / dy))
                pw, pn = geo[0] + c0 * dx, geo[1] - r0 * dy
                a = src.read(1, window=from_bounds(pw, pn - (r1 - r0) * dy, pw + (c1 - c0) * dx, pn,
                                                   src.transform), boundless=True, fill_value=0)
                out[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a[: out.shape[0] - r0, : out.shape[1] - c0]
    if out is None:
        raise RuntimeError("no raster tiles for this area")
    return out, geo


def _lookup(arr, geo, lat, lon):
    west, north, dx, dy = geo
    c = np.clip(((lon - west) / dx).astype(int), 0, arr.shape[1] - 1)
    r = np.clip(((north - lat) / dy).astype(int), 0, arr.shape[0] - 1)
    return arr[r, c]


def resample(path, step):
    """Points every `step` m along a [lat, lon] polyline: (lat, lon, metres along)."""
    p = np.asarray(path, dtype=float)
    lat0 = p[:, 0].mean()
    x = np.radians(p[:, 1]) * R * math.cos(math.radians(lat0))
    y = np.radians(p[:, 0]) * R
    cum = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    d = np.arange(0, cum[-1], step)
    return np.interp(d, cum, p[:, 0]), np.interp(d, cum, p[:, 1]), d, cum


def ele_at(ele, frac):
    """Heights at fractions 0-1 of the way round; `ele` is sampled evenly along the loop."""
    ele = np.asarray(ele, dtype=float)
    return np.interp(frac, np.linspace(0, 1, len(ele)), ele)


def land_cover(lat, lon, wc, geo, radius_m=25.0):
    """Per point: share of each class in a square of +-radius_m around it."""
    dlat = radius_m / R * 180 / math.pi
    dlon = dlat / math.cos(math.radians(float(np.mean(lat))))
    offs = np.linspace(-1, 1, 5)
    classes = []
    for a in offs:
        for b in offs:
            classes.append(_lookup(wc, geo, lat + a * dlat, lon + b * dlon))
    return np.stack(classes, axis=1)   # points x 25


def view_drop(lat, lon, ele, dsm, geo):
    """Per point: how far the land falls away, in metres: the walker's height minus the
    median surface height 0.8-3 km out, in the direction where that is lowest.

    A line-of-sight count over the 30 m surface model was tried first and failed: it found
    long views mostly over flat open fields, scored mapped viewpoints *below* random points,
    and did not track ScenicOrNot ratings around London. Land falling away does all three
    (docs/quality-trial.md)."""
    mlat = R * math.pi / 180
    mlon = mlat * math.cos(math.radians(float(np.mean(lat))))
    d = np.arange(800, 3001, 200)
    ang = np.linspace(0, 2 * math.pi, VIEW_RAYS, endpoint=False)
    out = np.zeros(len(lat))
    for i in range(len(lat)):
        la = lat[i] + np.outer(np.cos(ang), d) / mlat
        lo = lon[i] + np.outer(np.sin(ang), d) / mlon
        z = _lookup(dsm, geo, la, lo).astype(float)
        out[i] = ele[i] - np.median(z, axis=1).min()
    return out


def straight_runs(lat, lon, tol_m=STRAIGHT_TOL_M, min_m=STRAIGHT_MIN_M):
    """(start, end) indices of stretches at least min_m long that never stray more than
    tol_m from the straight line between their ends (points evenly spaced)."""
    mlat = R * math.pi / 180
    xy = np.c_[lon * mlat * math.cos(math.radians(float(np.mean(lat)))), lat * mlat]
    runs, i, n = [], 0, len(xy)

    def ok(i, j):
        a, b = xy[i], xy[j]
        ab = b - a
        L = np.hypot(*ab)
        if L == 0:
            return False
        p = xy[i:j + 1] - a
        return np.abs(p[:, 0] * ab[1] - p[:, 1] * ab[0]).max() / L <= tol_m

    while i < n - 1:
        j = i + 1
        while j + 1 < n and ok(i, j + 1):
            j += 1
        if np.hypot(*(xy[j] - xy[i])) >= min_m:
            runs.append((i, j))
            i = j
        else:
            i += 1
    return runs


def score(parts):
    """0-100 from the parts, each already 0-1."""
    # a part that could not be measured (None) is left out and the rest scaled up
    have = [k for k in WEIGHTS if parts.get(k) is not None]
    return 100 * sum(WEIGHTS[k] * parts[k] for k in have) / sum(WEIGHTS[k] for k in have)


def assess(route, wc, wc_geo, dsm, dsm_geo, extras_pts=None, metrics=None):
    """Parts (0-1) and plain numbers for one loop. route: dict with path, ele, paved_frac."""
    lat, lon, d, cum = resample(route["path"], STEP_M)
    cls = land_cover(lat, lon, wc, wc_geo)
    w = np.vectorize(lambda c: NATURE.get(int(c), 0.5))(cls)
    nature = float(w.mean())
    centre = cls[:, 12]
    built = (cls == 50).mean(axis=1) >= 0.2
    water = (land_cover(lat, lon, wc, wc_geo, radius_m=150.0) == 80).any(axis=1)
    trees = float((centre == 10).mean())
    open_nat = float(np.isin(centre, OPEN_NATURE).mean())
    crop = float((centre == 40).mean())
    grass = float((centre == 30).mean())

    vlat, vlon, vd, _ = resample(route["path"], VIEW_STEP_M)
    vele = ele_at(route["ele"], vd / cum[-1])
    drop = view_drop(vlat, vlon, vele, dsm, dsm_geo)
    has_view = drop >= VIEW_DROP_M
    km_view = float(has_view.sum() * VIEW_STEP_M / 1000)

    # straight stretches: dull, more so the longer, half as dull where there is a view
    view_at = np.interp(d, vd, has_view.astype(float))
    runs = straight_runs(lat, lon)
    straight_m = sum((d[j] - d[i]) * (1 - 0.5 * view_at[i:j + 1].mean()) for i, j in runs)
    longest = max((d[j] - d[i] for i, j in runs), default=0.0)

    n_extras = 0
    names = []
    if extras_pts is not None and len(extras_pts["lat"]):
        from scipy.spatial import cKDTree
        mlat = R * math.pi / 180
        mlon = mlat * math.cos(math.radians(float(lat.mean())))
        t = cKDTree(np.c_[lat * mlat, lon * mlon])
        q = np.c_[extras_pts["lat"] * mlat, extras_pts["lon"] * mlon]
        dist, _ = t.query(q)
        hit = np.where(dist < 75)[0]
        seen = set()
        for h in hit:
            key = (extras_pts["kind"][h], extras_pts["name"][h] or h)
            if key not in seen:
                seen.add(key)
                names.append(f'{extras_pts["kind"][h]}: {extras_pts["name"][h] or "unnamed"}')
        n_extras = sum(EXTRA_WEIGHT.get(k, 0.34) for k in {k for k, _ in seen if k in EXTRA_WEIGHT}) \
            + 0.34 * len({n for k, n in seen if k not in EXTRA_WEIGHT})

    km = float(cum[-1] / 1000)
    doubled = 0.0
    if metrics:
        doubled = (metrics["revisit_m"] + 0.3 * metrics["parallel_m"]) / 1000
    parts = {
        "nature": 0.8 * nature + 0.2 * float(water.mean() > 0.05),
        # a loop with a long view on a third of its points is as good as it gets
        # 30% of the loop with the land falling away is full marks
        "views": min(1.0, km_view / max(km, 0.1) / 0.30),
        "quiet": 1 - float(built.mean()),
        # 15% paved scores 0 (the list's cap is 10%)
        "surface": max(0.0, 1 - route["paved_frac"] / 0.15),
        # 10% of the loop doubled scores 0
        "once": max(0.0, 1 - doubled / max(km, 0.1) / 0.10),
        # a third of the loop on (view-less) straight stretches scores 0
        "winding": max(0.0, 1 - straight_m / 1000 / max(km, 0.1) / 0.33),
        "extras": min(n_extras, EXTRAS_CAP) / EXTRAS_CAP if extras_pts is not None else None,
    }
    facts = {
        "km": km, "trees": trees, "open_nature": open_nat, "farmland": crop, "grass": grass,
        "water_near": float(water.mean()), "built": float(built.mean()),
        "km_with_view": km_view, "max_drop": float(drop.max()),
        "view_spots": [[round(float(a), 5), round(float(b), 5)] for a, b in zip(vlat[has_view], vlon[has_view])],
        "straight_share": float(sum(d[j] - d[i] for i, j in runs) / 1000 / max(km, 0.1)),
        "longest_straight_m": float(longest),
        "doubled_km": doubled, "paved": route["paved_frac"], "extras": names,
    }
    return parts, facts


def reasons(parts, facts, mean_parts, n=2):
    """Up to n short labels (about 20 characters) for the parts where this loop beats the
    area's average the most, weighted as in the score."""
    km = max(facts["km"], 0.1)
    label = {
        "nature": f'{round(100 * (1 - facts["farmland"] - facts["built"]))}% woods & heath',
        "views": f'Views on {round(100 * facts["km_with_view"] / km)}%',  # no units: miles in the US
        "quiet": "Away from villages",
        "surface": "No tarmac" if facts["paved"] < 0.005 else f'{round(100 * facts["paved"])}% tarmac',
        "once": "No doubling back",
        "winding": "No long straights" if facts["straight_share"] < 0.03 else "Few straights",
        "extras": (facts["extras"][0].split(":")[0].capitalize() if facts["extras"] else ""),
    }
    gain = {k: WEIGHTS[k] * (parts[k] - mean_parts[k]) for k in WEIGHTS
            if parts.get(k) is not None and mean_parts.get(k) is not None and label[k]}
    best = sorted((k for k in gain if gain[k] > 0), key=lambda k: -gain[k])[:n]
    return [label[k] for k in best]
