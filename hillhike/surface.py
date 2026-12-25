"""Surface along a finished loop, stretch by stretch, for the site's surface strip and map.

Each loop gets `surface`: runs of [from_m, class, source], each lasting until the next run
starts (the last until the end of the loop). `from_m` is metres along the loop's `path`.
  class   paved | gravel | earth
  source  tag   (OpenStreetMap records it: surface=*, or tracktype=* on a track)
          guess (no surface recorded: guessed from the path type, as graph.classify does)
The loop's line is matched back to the walkable ways of the same extracts it was built
from, so this runs after `run` (or on a site's routes.js) without changing the search.
"""
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from .graph import PAVED, UNPAVED, classify
from .pbf import WALK

GRAVEL = {"gravel", "fine_gravel", "compacted", "pebblestone", "shells"}
TRACK = {"grade1": "paved", "grade2": "gravel", "grade3": "earth", "grade4": "earth", "grade5": "earth"}
WAY_STEP_M = 10.0   # way segments split into pieces of at most 10 m for the lookup
MAX_OFF_M = 8.0     # a loop point farther than this from any way keeps the previous class
TIE_M = 1.5         # ways this much farther than the nearest count as just as near (rounding of the path)
MAX_MISS = 0.03     # more loop than this without a way nearby: leave the loop without surface
MIN_RUN_M = 40.0    # shorter runs (junction noise) join their neighbour
R = 6371000.0


def kind(tags, weights):
    """(class, source) for a walkable way, or None if the search would not use it."""
    c = classify(tags, weights)
    if c is None:
        return None
    s = tags.get("surface", "").split(";")[0]
    if s in PAVED:
        return "paved", "tag"
    if s in GRAVEL:
        return "gravel", "tag"
    if s in UNPAVED:
        return "earth", "tag"
    if tags.get("highway") == "track" and tags.get("tracktype") in TRACK:
        return TRACK[tags["tracktype"]], "tag"
    return ("paved" if c[0] else "earth"), "guess"


def _xy(lat, lon, lat0):
    lat, lon = np.radians(lat), np.radians(lon)
    return np.c_[R * lon * np.cos(np.radians(lat0)), R * lat]


def _densify(xy, step):
    """Points every `step` metres along a polyline, with each point's distance along it."""
    seg = np.diff(xy, axis=0)
    ln = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.r_[0, np.cumsum(ln)]
    d = np.arange(0, cum[-1] + 1e-9, step)
    if d[-1] < cum[-1]:
        d = np.r_[d, cum[-1]]
    return np.c_[np.interp(d, cum, xy[:, 0]), np.interp(d, cum, xy[:, 1])], d


def _read_ways(files, boxes, weights):
    """Ways touching any of the boxes (s, w, n, e): list of (lat, lon, class, source)."""
    import osmium
    out = []
    for path in files:
        fp = (osmium.FileProcessor(str(path)).with_locations()
              .with_filter(osmium.filter.KeyFilter("highway")))
        for o in fp:
            if not o.is_way() or o.tags.get("highway") not in WALK:
                continue
            pts = [(n.lat, n.lon) for n in o.nodes if n.location.valid()]
            if len(pts) < 2:
                continue
            a = np.array(pts)
            if not any(((a[:, 0] >= s) & (a[:, 0] <= n) & (a[:, 1] >= w) & (a[:, 1] <= e)).any()
                       for s, w, n, e in boxes):
                continue
            k = kind(dict(o.tags), weights)
            if k:
                out.append((a[:, 0], a[:, 1], *k))
    return out


def _pieces(xy, step):
    """A polyline's segments, split into pieces of at most `step` metres: (a, b) arrays."""
    a, b = [], []
    for p, q in zip(xy[:-1], xy[1:]):
        k = max(1, int(np.ceil(np.hypot(*(q - p)) / step)))
        t = np.linspace(0, 1, k + 1)[:, None]
        pts = p + (q - p) * t
        a.append(pts[:-1])
        b.append(pts[1:])
    return np.vstack(a), np.vstack(b)


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    return np.hypot(*(a + ab * t[:, None] - p).T)


def runs_for(path, ways, lat0):
    """Surface runs for one loop path [[lat, lon], ...] against ways near it.

    The path's points lie on the edges the search walked (every fourth 5 m sample plus the bends), so each
    point is matched on its own, by exact distance to the way segments: interpolating between
    points would cut corners and pick up a road beside a field path."""
    pxy = _xy(np.array([p[0] for p in path]), np.array([p[1] for p in path]), lat0)
    dist = np.r_[0, np.cumsum(np.hypot(*np.diff(pxy, axis=0).T))]
    A, B, lab = [], [], []
    for i, (la, lo, _, _) in enumerate(ways):
        a, b = _pieces(_xy(la, lo, lat0), WAY_STEP_M)
        A.append(a)
        B.append(b)
        lab.append(np.full(len(a), i))
    if not A:
        return []
    A, B, lab = np.vstack(A), np.vstack(B), np.concatenate(lab)
    tree = cKDTree((A + B) / 2)
    cls, prev, miss = [], None, 0
    for p in pxy:
        idx = tree.query_ball_point(p, MAX_OFF_M + WAY_STEP_M / 2)
        if not idx:
            miss += 1
            cls.append(cls[-1] if cls else None)
            continue
        idx = np.array(idx)
        d = _seg_dist(p, A[idx], B[idx])
        best = d.min()
        if best > MAX_OFF_M:
            miss += 1
            cls.append(cls[-1] if cls else None)
            continue
        # at a junction, or where two ways share a line, stay on the way already followed
        near = set(lab[idx[d <= best + TIE_M]])
        way = prev if prev in near else lab[idx[d.argmin()]]
        prev = way
        cls.append((ways[way][2], ways[way][3]))
    if miss / len(pxy) > MAX_MISS:
        return []   # the loop leaves the extracts read (or the map changed): no surface rather than a wrong one
    first = next((c for c in cls if c), ("earth", "guess"))
    cls = [c or first for c in cls]
    runs = []
    for d, c in zip(dist, cls):
        if not runs or runs[-1][1:] != list(c):
            runs.append([float(d), *c])
    # junction noise: a run shorter than MIN_RUN_M takes its neighbour's class
    total = float(dist[-1])
    changed = True
    while changed and len(runs) > 1:
        changed = False
        for k in range(len(runs)):
            end = runs[k + 1][0] if k + 1 < len(runs) else total
            if end - runs[k][0] < MIN_RUN_M:
                if k == 0:
                    runs[1][0] = 0.0
                del runs[k]
                changed = True
                break
        merged = [runs[0]]
        for r in runs[1:]:
            if r[1:] == merged[-1][1:]:
                continue
            merged.append(r)
        runs = merged
    return [[round(r[0]), r[1], r[2]] for r in runs]


def annotate(routes, files, weights, pad_deg=0.003):
    """Add `surface` runs to each route dict (with `path` as [[lat, lon], ...])."""
    boxes = []
    for r in routes:
        la = [p[0] for p in r["path"]]
        lo = [p[1] for p in r["path"]]
        boxes.append((min(la) - pad_deg, min(lo) - pad_deg, max(la) + pad_deg, max(lo) + pad_deg))
    ways = _read_ways(files, boxes, weights)
    for r, (s, w, n, e) in zip(routes, boxes):
        near = [x for x in ways if ((x[0] >= s) & (x[0] <= n) & (x[1] >= w) & (x[1] <= e)).any()]
        runs = runs_for(r["path"], near, (s + n) / 2)
        if runs:
            r["surface"] = runs
        else:
            r.pop("surface", None)
    return routes


def paved_share(r):
    """Paved share from the runs, to compare with the search's paved_frac."""
    runs = r.get("surface")
    if not runs:
        return None
    ends = [x[0] for x in runs[1:]] + [runs and _path_len(r["path"])]
    return sum(e - x[0] for x, e in zip(runs, ends) if x[1] == "paved") / max(ends[-1], 1)


def _path_len(path):
    a = np.radians(np.array(path))
    dlat, dlon = np.diff(a[:, 0]), np.diff(a[:, 1])
    h = np.sin(dlat / 2) ** 2 + np.cos(a[:-1, 0]) * np.cos(a[1:, 0]) * np.sin(dlon / 2) ** 2
    return float((2 * R * np.arcsin(np.sqrt(h))).sum())


def annotate_file(routes_js, files, weights):
    """Rewrite a routes.js (window.HH_ROUTES=[...]) with `surface` on every loop."""
    p = Path(routes_js)
    head, body = p.read_text().split("=", 1)
    routes = json.loads(body.rstrip().rstrip(";"))
    annotate(routes, files, weights)
    p.write_text(head + "=" + json.dumps(routes, separators=(",", ":")) + ";\n")
    return routes
