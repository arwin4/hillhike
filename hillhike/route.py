"""Route profile, quality metrics and the score function."""
import numpy as np
from scipy.spatial import cKDTree


def smooth(e, window):
    if window <= 1 or len(e) < window:
        return e
    k = np.ones(window) / window
    return np.convolve(np.pad(e, window // 2, mode="edge"), k, mode="valid")[:len(e)]


def hysteresis_gain(e, thr):
    up = down = 0.0
    ref = e[0]
    for v in e[1:]:
        if v - ref > thr:
            up += v - ref
            ref = v
        elif ref - v > thr:
            down += ref - v
            ref = v
    return up, down


def extrema(e, h):
    """Alternating turning points where each swing is at least h metres."""
    pts = []
    lo_i = hi_i = 0
    trend = 0
    for i in range(1, len(e)):
        if trend >= 0:
            if e[i] > e[hi_i]:
                hi_i = i
            elif e[hi_i] - e[i] >= h:
                pts.append(("max", hi_i))
                trend, lo_i = -1, i
        if trend <= 0:
            if e[i] < e[lo_i]:
                lo_i = i
            elif e[i] - e[lo_i] >= h:
                pts.append(("min", lo_i))
                trend, hi_i = 1, i
    return pts


def revisit_length(xy, cum, radius, gap, min_run):
    """Metres of route lying within `radius` of an earlier part of the route that is
    more than `gap` metres back, counting only runs longer than `min_run`
    (so plain crossings are free)."""
    tree = cKDTree(xy)
    pairs = tree.query_pairs(radius, output_type="ndarray")
    flag = np.zeros(len(xy), dtype=bool)
    if len(pairs):
        i, j = pairs[:, 0], pairs[:, 1]
        far = np.abs(cum[j] - cum[i]) > gap
        later = np.maximum(i, j)[far]
        flag[later] = True
    total = 0.0
    start = None
    for k in range(len(flag) + 1):
        on = k < len(flag) and flag[k]
        if on and start is None:
            start = k
        elif not on and start is not None:
            run = cum[k - 1] - cum[start]
            if run >= min_run:
                total += run
            start = None
    return total


def repeated_climbs(xy, cum, e, h, radius, gap):
    """Climbs (min->max swings of at least h m) whose top is near an earlier top."""
    ext = extrema(e, h)
    tops = [i for kind, i in ext if kind == "max"]
    count = 0
    for k, i in enumerate(tops):
        for j in tops[:k]:
            if cum[i] - cum[j] > gap and np.hypot(*(xy[i] - xy[j])) < radius:
                count += 1
                break
    return count, len(tops)


def metrics(xy, ele, paved_len, cfg):
    m = cfg["metrics"]
    seg = np.hypot(*np.diff(xy, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    dist = float(cum[-1])
    step = max(dist / max(len(xy) - 1, 1), 1.0)
    e = smooth(np.asarray(ele, dtype=float), max(1, int(round(m["smooth_m"] / step))))
    gain, loss = hysteresis_gain(e, m["gain_threshold_m"])
    revisit = revisit_length(xy, cum, m["revisit_radius_m"], m["revisit_gap_m"], m["revisit_min_run_m"])
    rep, climbs = repeated_climbs(xy, cum, e, m["climb_min_m"], m["summit_radius_m"], m["revisit_gap_m"])
    return {
        "km": dist / 1000.0,
        "gain": gain,
        "gain_per_km": gain / max(dist / 1000.0, 0.1),
        "paved_frac": paved_len / max(dist, 1.0),
        "revisit_m": revisit,
        "repeat_climbs": rep,
        "climbs": climbs,
        "max_ele": float(e.max()),
        "min_ele": float(e.min()),
    }


def feasible(mt, reuse, cfg):
    c = cfg["constraints"]
    return (reuse == 0 and c["min_km"] <= mt["km"] <= c["max_km"]
            and mt["paved_frac"] <= c["max_paved_frac"])


def score(mt, reuse, cfg):
    s = cfg["score"]
    c = cfg["constraints"]
    v = (mt["gain"] - s["per_km"] * mt["km"]
         - s["per_revisit_m"] * mt["revisit_m"]
         - s["per_repeat_climb"] * mt["repeat_climbs"])
    # soft versions of the hard constraints, so the search can climb toward feasibility
    v -= 300 * reuse
    v -= 60 * max(0.0, c["min_km"] - mt["km"]) + 60 * max(0.0, mt["km"] - c["max_km"])
    v -= 2000 * max(0.0, mt["paved_frac"] - c["max_paved_frac"])
    return v


def route_geometry(net, nodes):
    """Concatenate edge samples along a node path. Returns xy, ele, edge ids, paved length."""
    xs, es, eids = [], [], []
    paved = 0.0
    for k, (u, v) in enumerate(zip(nodes[:-1], nodes[1:])):
        e = net.pair_edge[(u, v)]
        s, z = net.sxy[e], net.sele[e]
        if net.ea[e] != u:
            s, z = s[::-1], z[::-1]
        if k:
            s, z = s[1:], z[1:]
        xs.append(s)
        es.append(z)
        eids.append(e)
        if net.epaved[e]:
            paved += net.elen[e]
    return np.vstack(xs), np.concatenate(es), eids, paved


def evaluate(net, nodes, cfg):
    xy, ele, eids, paved = route_geometry(net, nodes)
    mt = metrics(xy, ele, paved, cfg)
    reuse = len(eids) - len(set(eids))
    return mt, reuse, score(mt, reuse, cfg), xy, ele
