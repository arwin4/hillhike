"""Redraw a published loop on the OpenStreetMap paths it was built from, when its candidate
pool is gone: snap the stored line (~20 m spacing) to nearby path nodes and join them along
the paths, so the line follows the bends again. The loop, its figures and its profile stay as
published; a loop whose redraw strays from the stored line is left as it was."""
import html
import json
import re
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from .geo import LocalProj
from .surface import WALK

SNAP_M = 12        # a stored point counts only if a path node is this close
MAX_STRAY_M = 15   # every stored point must lie this close to the redrawn line
MAX_LEN_DIFF = 0.03


def _read(files, boxes):
    """Walkable ways touching the boxes: node id -> (lat, lon), and node-id pairs."""
    import osmium
    loc, pairs = {}, []
    for path in files:
        fp = (osmium.FileProcessor(str(path)).with_locations()
              .with_filter(osmium.filter.KeyFilter("highway")))
        for o in fp:
            if not o.is_way() or o.tags.get("highway") not in WALK:
                continue
            ns = [(n.ref, n.lat, n.lon) for n in o.nodes if n.location.valid()]
            if len(ns) < 2:
                continue
            a = np.array([(la, lo) for _, la, lo in ns])
            if not any(((a[:, 0] >= s) & (a[:, 0] <= n) & (a[:, 1] >= w) & (a[:, 1] <= e)).any()
                       for s, w, n, e in boxes):
                continue
            for ref, la, lo in ns:
                loc[ref] = (la, lo)
            pairs += [(p[0], q[0]) for p, q in zip(ns[:-1], ns[1:])]
    return loc, pairs


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    return np.hypot(*(a + ab * t[:, None] - p).T)


def _length(xy):
    return float(np.hypot(*np.diff(xy, axis=0).T).sum())


def redraw(path, loc, pairs, km=None):
    """New [[lat, lon], ...] for a stored path, or None when the redraw doesn't hold."""
    P = np.array(path)
    proj = LocalProj(float(P[:, 0].mean()), float(P[:, 1].mean()))
    ids = list(loc)
    if not ids:
        return None
    idx = {k: i for i, k in enumerate(ids)}
    ll = np.array([loc[k] for k in ids])
    nxy = np.column_stack(proj.fwd(ll[:, 0], ll[:, 1]))
    sxy = np.column_stack(proj.fwd(P[:, 0], P[:, 1]))
    e = np.array([(idx[a], idx[b]) for a, b in pairs if a in idx and b in idx])
    w = np.hypot(*(nxy[e[:, 0]] - nxy[e[:, 1]]).T) + 1e-3
    n = len(ids)
    g = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    d, near = cKDTree(nxy).query(sxy)
    seq = [int(v) for v, dd in zip(near, d) if dd <= SNAP_M]
    seq = [v for i, v in enumerate(seq) if i == 0 or v != seq[i - 1]]
    if len(seq) < 3:
        return None
    out, u, miss = [seq[0]], seq[0], 0
    for v in seq[1:]:
        lim = 3 * float(np.hypot(*(nxy[u] - nxy[v]))) + 60
        dist, pred = dijkstra(g, indices=u, return_predecessors=True, limit=lim)
        if not np.isfinite(dist[v]):
            # a node on a path not joined to this one (a bridge over it, say): skip it
            miss += 1
            if miss > 5:
                return None
            continue
        miss, step, k = 0, [], v
        while k != u:
            step.append(k)
            k = pred[k]
        out += step[::-1]
        u = v
    # drop out-and-back spurs (a stored point snapped to a side path's node): A-B-A -> A
    st = []
    for v in out:
        if len(st) >= 2 and st[-2] == v:
            st.pop()
        elif not st or st[-1] != v:
            st.append(v)
    out = st
    xy = nxy[out]
    # each stored point near the new line, and the length close to the published one
    a, b = xy[:-1], xy[1:]
    stray = max(float(_seg_dist(p, a, b).min()) for p in sxy)
    if stray > MAX_STRAY_M or abs(_length(xy) / (km * 1000 if km else _length(sxy)) - 1) > MAX_LEN_DIFF:
        return None
    # close the loop on the stored start, which may lie between two nodes
    lat, lon = proj.inv(xy[:, 0], xy[:, 1])
    return [[float(P[0, 0]), float(P[0, 1])]] + [[float(x), float(y)] for x, y in zip(lat, lon)] + \
           [[float(P[-1, 0]), float(P[-1, 1])]]


def _gpx(js_text):
    """The GPX text inside a gpx/<file>.js wrapper: window.HH_GPX("file", "<gpx>");"""
    return json.loads(js_text[js_text.index(",") + 1:js_text.rindex(")")])


def reshape_file(routes_js, files, pad_deg=0.003):
    """Redraw every loop in routes.js on the paths; returns the files left unchanged."""
    from .output import write_gpx
    p = Path(routes_js)
    head, body = p.read_text().split("=", 1)
    routes = json.loads(body.rstrip().rstrip(";"))
    boxes = []
    for r in routes:
        a = np.array(r["path"])
        boxes.append((a[:, 0].min() - pad_deg, a[:, 1].min() - pad_deg,
                      a[:, 0].max() + pad_deg, a[:, 1].max() + pad_deg))
    loc, pairs = _read(files, boxes)
    held = []
    gdir = p.parent / "gpx"
    for r, (s, w, n, e) in zip(routes, boxes):
        sub = {k: v for k, v in loc.items() if s <= v[0] <= n and w <= v[1] <= e}
        new = redraw(r["path"], sub, [q for q in pairs if q[0] in sub and q[1] in sub], r["km"])
        if new is None:
            held.append(r["file"])
            continue
        gfile = gdir / (r["file"] + ".js")
        old = _gpx(gfile.read_text())
        G = np.array(re.findall(r'lat="([-\d.]+)" lon="([-\d.]+)"><ele>([-\d.]+)</ele>', old), float)
        name = html.unescape(re.search(r"<name>(.*?)</name>", old).group(1))
        desc = re.search(r"<desc>(.*?)</desc>", old)
        # heights along the new line from the old GPX, by share of the distance walked
        A = np.array(new)
        proj = LocalProj(float(A[:, 0].mean()), float(A[:, 1].mean()))
        cum = lambda q: np.r_[0, np.cumsum(np.hypot(*np.diff(np.column_stack(proj.fwd(q[:, 0], q[:, 1])), axis=0).T))]
        cn, co = cum(A), cum(G[:, :2])
        ele = np.interp(cn / cn[-1], co / co[-1], G[:, 2])
        tmp = p.parent / r["file"]
        write_gpx(tmp, name, html.unescape(desc.group(1)) if desc else "",
                  A[:, 0], A[:, 1], ele)
        gfile.write_text(f"window.HH_GPX({json.dumps(r['file'])},{json.dumps(tmp.read_text())});\n")
        tmp.unlink()
        r["path"] = [[round(a, 6), round(b, 6)] for a, b in new]
    p.write_text(head + "=" + json.dumps(routes, separators=(",", ":")) + ";\n")
    print(f"redrew {len(routes) - len(held)} of {len(routes)} loops in {p}")
    if held:
        print(f"  left as they were (redraw strayed): {', '.join(held)}")
    return held
