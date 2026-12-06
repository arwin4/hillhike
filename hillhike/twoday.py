"""Two-day loops: one loop of 40-60 km with an overnight stop at a hotel, hostel or guest house.

The loop is searched exactly like a day loop (same routing, same metrics, same score), with the
total length as the only change. A loop is kept when some point on it, where day 1 and day 2
are each 20-30 km, has a lodging within a short walk. Start points are the same free car parks
and stations as for day loops, so the car stays at the start; the overnight stop is where the
walker sleeps, not where the car is parked.
"""
import hashlib
import json
import os
import pickle
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from . import cli, lodging
from .route import metrics
from .output import slug


def day_split(xy, lodge_xy, lodges, tw):
    """Pick the overnight point on a loop polyline (local metres).

    Returns None when no point fits; otherwise the index of the point, the two day lengths, and
    the lodging used. Among the points that fit, the one nearest the middle of the loop wins,
    then the one with the nearest lodging.
    """
    if lodge_xy is None or len(xy) < 3:
        return None
    seg = np.hypot(*np.diff(xy, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]
    lo, hi = tw["day_min_km"] * 1000.0, tw["day_max_km"] * 1000.0
    ok = (cum >= lo) & (cum <= hi) & (total - cum >= lo) & (total - cum <= hi)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return None
    dist, j = lodge_xy.query(xy[idx])
    near = dist <= tw["lodging_radius_m"]
    if not near.any():
        return None
    idx, dist, j = idx[near], dist[near], j[near]
    best = np.lexsort((dist, np.abs(cum[idx] - total / 2)))[0]
    k = int(idx[best])
    return {"index": k, "day1_km": cum[k] / 1000.0, "day2_km": (total - cum[k]) / 1000.0,
            "lodging": lodges[int(j[best])], "lodging_m": float(dist[best])}


def overlap_share(xy, other_tree, radius):
    """Share of the points of xy lying within radius of another loop."""
    if other_tree is None:
        return 0.0
    d, _ = other_tree.query(xy)
    return float((d <= radius).mean())


def day_gain(xy, ele, cfg):
    """Climbing and length of one day, for the report (paved share is not split per day)."""
    mt = metrics(xy, ele, 0.0, cfg)
    return {"km": round(mt["km"], 1), "gain": round(mt["gain"])}


def write_gpx(path, name, lat1, lon1, ele1, lat2, lon2, ele2, wpts):
    def seg(lat, lon, ele):
        pts = "\n".join(f'      <trkpt lat="{a:.6f}" lon="{b:.6f}"><ele>{z:.1f}</ele></trkpt>'
                        for a, b, z in zip(lat, lon, ele))
        return f"    <trkseg>\n{pts}\n    </trkseg>"
    days = f"""  <trk>
    <name>{name} day 1</name>
{seg(lat1, lon1, ele1)}
  </trk>
  <trk>
    <name>{name} day 2</name>
{seg(lat2, lon2, ele2)}
  </trk>"""
    waypoints = "\n".join(
        f'  <wpt lat="{la:.6f}" lon="{lo:.6f}"><name>{n}</name></wpt>' for n, la, lo in wpts)
    Path(path).write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="hillhike" xmlns="http://www.topografix.com/GPX/1/1">
  <metadata><name>{name}</name></metadata>
{waypoints}
{days}
</gpx>
""")


def write_preview(path, xy, k, start_xy, lodge_xy, title):
    """A plain SVG of the two days: day 1 in one colour, day 2 in another, the bed marked."""
    w, h, pad = 640, 480, 24
    x0, y0 = xy.min(axis=0)
    x1, y1 = xy.max(axis=0)
    s = min((w - 2 * pad) / max(x1 - x0, 1.0), (h - 2 * pad) / max(y1 - y0, 1.0))

    def p(pt):
        return (pad + (pt[0] - x0) * s, h - pad - (pt[1] - y0) * s)

    def line(pts, colour):
        return (f'<polyline fill="none" stroke="{colour}" stroke-width="3" stroke-linejoin="round" '
                f'points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in map(p, pts))}"/>')

    sx, sy = p(start_xy)
    bx, by = p(lodge_xy)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
           f'<rect width="100%" height="100%" fill="#fbf8f1"/>'
           f'<text x="{pad}" y="{pad - 6}" font-family="sans-serif" font-size="14">{title}</text>'
           f'{line(xy[:k + 1], "#c2410c")}{line(xy[k:], "#1d4ed8")}'
           f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="6" fill="#111"/>'
           f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="6" fill="#fff" stroke="#111" stroke-width="2"/>'
           f'</svg>')
    Path(path).write_text(svg)


def lodging_pass(cfg, base, cache_dir):
    """Lodgings for every hotspot whose list is not cached yet (one pass over the extracts)."""
    files = cli._extracts(cfg, base)
    todo = {cli.area_key(h, cfg): cli.bbox_around(h["lat"], h["lon"], h["r_km"] + cli.margin_km(cfg))
            for h in cfg["hotspots"]
            if not (cache_dir / f"lodging_{cli.area_key(h, cfg)}_v{lodging.LODGING_VERSION}.json").exists()}
    if todo and files:
        print(f"Reading overnight places from {len(files)} extracts for {len(todo)} areas...")
        lodging.extract(files, todo, cache_dir)


def select(found, tw):
    """Best loops first; at most max_per_region per area and no two loops sharing much road."""
    chosen, trees = [], []
    per_region = {}
    for c in sorted(found, key=lambda c: -c["score"]):
        if per_region.get(c["region"], 0) >= tw["max_per_region"]:
            continue
        if any(overlap_share(c["xy"], t, 150.0) > tw["max_overlap"] for t in trees):
            continue
        chosen.append(c)
        trees.append(cKDTree(c["xy"]))
        per_region[c["region"]] = per_region.get(c["region"], 0) + 1
    return chosen


def run(cfg_path, only=None):
    cfg = cli.load_cfg(cfg_path)
    base = Path(cfg_path).resolve().parent
    cache_dir = base / cfg["cache_dir"]
    out_dir = base / cfg["out_dir"]
    cache_dir.mkdir(exist_ok=True)
    out_dir.mkdir(exist_ok=True)
    tw = cfg["two_day"]
    workers = cfg["search"]["workers"] or os.cpu_count()
    cli.extract_pbf(cfg, base, cache_dir)
    lodging_pass(cfg, base, cache_dir)
    found = []
    pool_path = cache_dir / "twoday_pool.pkl"
    pool = pickle.loads(pool_path.read_bytes()) if pool_path.exists() else {}
    for h in cfg["hotspots"]:
        if only and only.lower() not in h["name"].lower():
            continue
        print(f"== {h['name']}")
        # a hotspot may raise the search effort on its own (its `search:` block)
        hcfg = {**cfg, "search": {**cfg["search"], **h.get("search", {})},
                "constraints": {**cfg["constraints"], **h.get("constraints", {})}}
        sig = hashlib.sha1(json.dumps(
            [h, hcfg["search"], hcfg["constraints"], tw, cfg["score"], cfg["metrics"],
             cfg["surface_weights"], lodging.LODGING_VERSION], sort_keys=True, default=str
        ).encode()).hexdigest()[:12]
        key = f"{h['name']}|{sig}"
        if key in pool:
            print(f"  {len(pool[key])} two-day candidates cached")
            found.extend(pool[key])
            continue
        net, starts = cli.prepare(h, hcfg, cache_dir)
        lodges = lodging.load(cache_dir / f"lodging_{cli.area_key(h, cfg)}_v{lodging.LODGING_VERSION}.json")
        lodge_xy = None
        if lodges:
            lx, ly = net.proj.fwd([p["lat"] for p in lodges], [p["lon"] for p in lodges])
            lodge_xy = cKDTree(np.column_stack([lx, ly]))
        print(f"  {len(starts)} starts, {len(lodges)} overnight places")
        if not starts or lodge_xy is None:
            continue
        t0 = time.time()
        jobs = [(s, 1000 + i) for i, s in enumerate(starts)]
        with Pool(min(workers, len(jobs)), initializer=cli._init, initargs=(net, hcfg)) as p:
            results = p.map(cli._work, jobs)
        n_loops = n_fit = 0
        mine = []
        for res in results:
            for r in res:
                n_loops += 1
                split = day_split(r["xy"], lodge_xy, lodges, tw)
                if split is None:
                    continue
                n_fit += 1
                lat, lon = net.proj.inv(r["xy"][:, 0], r["xy"][:, 1])
                mine.append({
                    "region": h["name"], "score": r["score"], "metrics": r["metrics"],
                    "start": {k: v for k, v in r["start"].items() if k != "node"},
                    "xy": r["xy"], "ele": r["ele"], "lat": lat, "lon": lon, "split": split,
                })
        print(f"  {n_loops} loops, {n_fit} with a bed at the right point, {time.time() - t0:.0f}s")
        found.extend(mine)
        pool[key] = mine
        pool_path.write_bytes(pickle.dumps(pool))
    chosen = select(found, tw)
    export(cfg, chosen, out_dir)


def export(cfg, chosen, out_dir):
    tw = cfg["two_day"]
    summary = []
    for i, c in enumerate(chosen, 1):
        sp = c["split"]
        k = sp["index"]
        bed = sp["lodging"]
        name = f"{c['region']} two-day {i}"
        stem = f"{i:02d}-{slug(c['region'])}-{round(c['metrics']['km'])}km"
        lat, lon, ele = c["lat"], c["lon"], c["ele"]
        d1 = day_gain(c["xy"][:k + 1], c["ele"][:k + 1], cfg)
        d2 = day_gain(c["xy"][k:], c["ele"][k:], cfg)
        wpts = [("Start (car park)", c["start"]["lat"], c["start"]["lon"]),
                (f"Overnight: {bed['name']}", bed["lat"], bed["lon"])]
        write_gpx(out_dir / f"{stem}.gpx", name, lat[:k + 1], lon[:k + 1], ele[:k + 1],
                  lat[k:], lon[k:], ele[k:], wpts)
        write_preview(out_dir / f"{stem}.svg", c["xy"], k, c["xy"][0], sp_xy(c, sp), name)
        row = {
            "name": name, "file": f"{stem}.gpx", "preview": f"{stem}.svg",
            "start": c["start"]["name"], "km": round(c["metrics"]["km"], 1),
            "gain_m": round(c["metrics"]["gain"]), "paved_frac": round(c["metrics"]["paved_frac"], 3),
            "day1": d1, "day2": d2, "overnight": bed["name"], "overnight_kind": bed["kind"],
            "overnight_walk_m": round(sp["lodging_m"]), "score": round(c["score"], 1),
        }
        summary.append(row)
    (out_dir / "twoday.json").write_text(json.dumps(summary, indent=1))
    lines = ["# Two-day loops", ""]
    for r in summary:
        lines.append(
            f"- **{r['name']}**: {r['km']} km, {r['gain_m']} m climbing, paved {r['paved_frac']:.0%}. "
            f"Start {r['start']}. Day 1 {r['day1']['km']} km, day 2 {r['day2']['km']} km. "
            f"Overnight at {r['overnight']} ({r['overnight_kind']}), {r['overnight_walk_m']} m from the "
            f"route. Files: [{r['file']}]({r['file']}), [preview]({r['preview']}).")
    (out_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    print(f"{len(summary)} two-day loops written to {out_dir}")


def sp_xy(c, sp):
    """The overnight lodging in the same local metres as the loop, for the preview."""
    return c["xy"][sp["index"]]
