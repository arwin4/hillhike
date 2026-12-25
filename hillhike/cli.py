"""Command line: `python -m hillhike run` and `python -m hillhike score FILE.gpx`."""
import argparse
import hashlib
import json
import math
import os
import pickle
import shutil
import sys
import subprocess
import time
import xml.etree.ElementTree as ET
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import requests
import yaml

from . import caraccess, osm
from .dem import DEM, make_raster
from .geo import LocalProj, haversine, keep_shape, resample
from .graph import CLASSIFY_VERSION, Net
from .output import bundle_index, slug, write_gpx, write_index
from .route import evaluate, feasible, metrics
from . import scenery
from .scan import auto_hotspots, check, detect
from .search import Searcher
from .select import cells_of, pick

KM_LAT = 1 / 110.574


def load_cfg(path):
    cfg = yaml.safe_load(Path(path).read_text())
    cfg["_base"] = str(Path(path).resolve().parent)
    return cfg


def bbox_around(lat, lon, r_km):
    dlat = r_km * KM_LAT
    dlon = r_km / (111.32 * math.cos(math.radians(lat)))
    return (lat - dlat, lon - dlon, lat + dlat, lon + dlon)


# ---- drive time ------------------------------------------------------------------
def drive_minutes(home, lat, lon, cache):
    key = f"{lat:.4f},{lon:.4f}"
    if key in cache:
        return cache[key]
    url = (f"https://router.project-osrm.org/route/v1/driving/"
           f"{home['lon']},{home['lat']};{lon},{lat}?overview=false")
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": osm.USER_AGENT})
            if r.status_code == 200 and r.json().get("routes"):
                cache[key] = r.json()["routes"][0]["duration"] / 60.0
                return cache[key]
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 * (attempt + 1))
    return None


# ---- cache keys ---------------------------------------------------------------------
# Every cached file carries a short hash of the settings it was built from, so
# changing config.yaml never silently reuses stale data. Old files are simply
# left behind; delete cache/ to reclaim the space.
def _h(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:8]


def margin_km(cfg):
    """How far beyond the start radius the path network is loaded. Grows with the
    maximum loop length so long loops are not clipped at the edge of the map."""
    return max(cfg["margin_km"], cfg["constraints"]["max_km"] / 5)


def area_key(h, cfg):
    """Key for map data of one area (paths, start points, places)."""
    return f"{slug(h['name'])}-{_h([h['lat'], h['lon'], h['r_km'], margin_km(cfg)])}"


def net_path(h, cfg, cache_dir):
    parts = [area_key(h, cfg), cfg["surface_weights"], cfg["dem_resolution_m"], h["dem"],
             h.get("max_drive_min", cfg["max_drive_min"]), cfg["home"],
             cfg["search"]["starts_per_hotspot"], scenery.SCENERY_VERSION, CLASSIFY_VERSION, ("access", caraccess.VERSION)]
    if not cfg.get("drive_times", True):   # only when off, so existing caches keep their keys
        parts.append(False)
    k = _h(parts)
    return cache_dir / f"net_{area_key(h, cfg)}_{k}.pkl"


def search_fp(h, cfg):
    """Fingerprint of everything that affects the loops found in one area."""
    s = dict(cfg["search"])
    if s.get("engine") == "python":
        del s["engine"]                    # the default: keeps results cached before the setting
    parts = [net_path(h, cfg, Path(".")).name, cfg["constraints"], cfg["score"], s, cfg["metrics"]]
    if cfg.get("selection", {}).get("length_classes"):   # they steer the search's targets
        parts.append(cfg["selection"]["length_classes"])
    return _h(parts)


# ---- per-hotspot preparation ----------------------------------------------------
class TooUrban(ValueError):
    pass


def prepare(h, cfg, cache_dir):
    name = h["name"]
    gpath = net_path(h, cfg, cache_dir)
    if gpath.exists():
        net, starts = pickle.loads(gpath.read_bytes())
        return net, starts
    key = area_key(h, cfg)
    bbox = bbox_around(h["lat"], h["lon"], h["r_km"] + margin_km(cfg))
    wfile = cache_dir / f"ways_{key}.json"
    if wfile.exists():
        ways = json.loads(wfile.read_text())["elements"]
    else:
        print(f"  downloading paths from Overpass")
        ways = osm.fetch_ways(bbox, cache_dir)
    cap = cfg["search"].get("max_area_ways", 150000)
    if len(ways) > cap:
        # a city district, not hiking country, and too big for a runner's memory
        raise TooUrban(f"{len(ways)} ways, over search.max_area_ways ({cap})")
    print(f"  {len(ways)} ways; downloading elevation")
    rasters = [make_raster(p, cache_dir, res=cfg["dem_resolution_m"]) for p in h["dem"]]
    dem = DEM(rasters)
    dem.ensure_bbox(bbox)
    proj = LocalProj(h["lat"], h["lon"])
    polys = scenery.load_polygons(cache_dir / f"scenic_{key}.json")
    net = Net.build(ways, proj, dem, cfg["surface_weights"], scenic=polys)
    print(f"  network: {net.stats()}")
    sb = bbox_around(h["lat"], h["lon"], h["r_km"])
    sfile = cache_dir / f"starts_{key}.json"
    raw = json.loads(sfile.read_text()) if sfile.exists() else osm.fetch_starts(sb, cache_dir)
    pfile = cache_dir / f"places_{key}.json"
    places = json.loads(pfile.read_text()) if pfile.exists() else []
    for st in raw:
        near = nearest_place(places, st["lat"], st["lon"])
        if near and st["kind"] == "parking":
            st["name"] = (f"{st['name']}, {near}" if st["name"] != "parking"
                          else f"parking near {near}")
    starts = choose_starts(net, raw, cfg, cache_dir, h.get("max_drive_min", cfg["max_drive_min"]))
    gpath.write_bytes(pickle.dumps((net, starts)))
    return net, starts


def nearest_place(places, lat, lon):
    best, bd = None, 4000.0
    for p in places:
        d = haversine(lat, lon, p["lat"], p["lon"])
        # villages and towns are better landmarks than tiny localities
        if p["place"] in ("town", "village"):
            d *= 0.6
        if d < bd:
            best, bd = p["name"], d
    return best


def choose_starts(net, raw, cfg, cache_dir, max_drive=None):
    dc_path = cache_dir / "drive_cache.json"
    dcache = json.loads(dc_path.read_text()) if dc_path.exists() else {}
    seen = []
    cand = []
    # rank start points by the relief of the surrounding 1.5 km
    ranked = []
    for s in raw:
        if "Draisine" in s["name"]:
            continue
        x, y = net.proj.fwd(s["lat"], s["lon"])
        node = net.nearest_node(float(x), float(y), 300)
        if node is None:
            continue
        near = net.nodes_near(float(x), float(y), 1500)
        relief = float(np.ptp(net.nele[near])) if len(near) else 0.0
        ranked.append((relief + (5 if s["kind"] == "station" else 0), s, node, float(x), float(y)))
    ranked.sort(key=lambda t: -t[0])
    for relief, s, node, x, y in ranked:
        if any(math.hypot(x - a, y - b) < 1200 for a, b in seen):
            continue
        mins = (drive_minutes(cfg["home"], s["lat"], s["lon"], dcache)
                if cfg.get("drive_times", True) else None)
        if mins is not None and max_drive is not None and mins > max_drive:
            continue
        seen.append((float(x), float(y)))
        cand.append({**s, "node": node, "drive_min": mins, "relief": round(relief)})
        if len(cand) >= cfg["search"]["starts_per_hotspot"]:
            break
    dc_path.write_text(json.dumps(dcache))
    return cand


# ---- search (parallel over start points) ---------------------------------------
_W = {}


def _init(net, cfg):
    _W["net"], _W["cfg"] = net, cfg


def _work(args):
    start, seed = args
    s = Searcher(_W["net"], _W["cfg"], seed=seed)
    cs = _W["cfg"]["search"]
    res = s.run_start(start["node"], cs["trials_per_start"], cs["improve_iters"])
    for r in res:
        r["start"] = start
    return res


CORE = Path(__file__).resolve().parent.parent / "core"


def rust_params(cfg):
    """The search settings as name=value pairs for the Rust binary, with the same defaults as
    search.py and route.py where a profile leaves a setting out."""
    c, sc, m, s = cfg["constraints"], cfg["score"], cfg["metrics"], cfg["search"]
    if not s.get("relief", True):
        raise SystemExit("search.engine: rust has no relief: false; use engine: python")
    p = {
        "min_km": c["min_km"], "max_km": c["max_km"], "max_paved_frac": c["max_paved_frac"],
        "per_km": sc["per_km"], "per_revisit_m": sc["per_revisit_m"],
        "per_repeat_climb": sc["per_repeat_climb"], "per_parallel_m": sc.get("per_parallel_m", 0.0),
        "per_scenic_km": sc.get("per_scenic_km", 0.0),
        "smooth_m": m["smooth_m"], "gain_threshold_m": m["gain_threshold_m"],
        "revisit_radius_m": m["revisit_radius_m"], "revisit_gap_m": m["revisit_gap_m"],
        "revisit_min_run_m": m["revisit_min_run_m"], "climb_min_m": m["climb_min_m"],
        "summit_radius_m": m["summit_radius_m"], "parallel_radius_m": m.get("parallel_radius_m", 0.0),
        "climb_bonus": s["climb_bonus"], "corridor_factor": s["corridor_factor"],
        "waypoint_radius_m": s["waypoint_radius_m"], "grasp_prob": s.get("grasp_prob", 0.0),
        "grasp_paved_weight": s.get("grasp_paved_weight", 0.3),
        "scenery_discount": s.get("scenery_discount", 0.0),
        "trials": s["trials_per_start"], "iters": s["improve_iters"],
    }
    classes = cfg.get("selection", {}).get("length_classes")
    if classes:                             # trial targets take turns over them, as in search.py
        p["length_classes"] = ";".join(f"{lo}:{hi}" for lo, hi in classes)
    return ",".join(f"{k}={v}" for k, v in p.items())


def rust_binary():
    """The Rust search binary, kept up to date with core/ (cargo comes with the GitHub runners;
    a build with nothing changed takes a second)."""
    exe = CORE / "target" / "release" / "hillhike-core"
    if shutil.which("cargo"):
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=CORE, check=True)
    elif not exe.exists():
        raise SystemExit("search.engine: rust needs cargo (https://rustup.rs) or a built core/ binary")
    return exe


def rust_search(net, starts, cfg, cache_dir, workers):
    """Search all start points with the Rust binary; returns, per start, the loops in the same
    form as search.run_start. Python measures each loop again (route.evaluate), so the scores,
    metrics and rules applied downstream are exactly those of the Python search."""
    from . import graphbin
    hhg, out = cache_dir / "rust_area.hhg", cache_dir / "rust_area.json"
    graphbin.write(net, starts, hhg)
    subprocess.run([str(rust_binary()), str(hhg), rust_params(cfg), "seed=1000",
                    "--threads", str(workers), "--json", str(out)], check=True, stdout=subprocess.DEVNULL)
    found = json.loads(out.read_text())
    hhg.unlink()
    out.unlink()
    by_node = {}
    for f in found:
        nodes = [int(n) for n in f["nodes"]]
        mt, reuse, sc, xy, ele = evaluate(net, nodes, cfg)
        if feasible(mt, reuse, cfg):
            by_node.setdefault(int(f["start"]), []).append(
                {"nodes": nodes, "metrics": mt, "score": sc, "xy": xy, "ele": ele})
    results = []
    for st in starts:
        res = by_node.get(int(st["node"]), [])
        for r in res:
            r["start"] = st
        results.append(res)
    return results


def _extracts(cfg, base):
    """The configured .osm.pbf extracts that are on disk. A missing one is skipped with a note
    (scan.py says so too): its roads and land cover are simply not read."""
    files = [base / f for f in cfg.get("pbf_files", [])]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        print(f"  note: skipping missing map extract(s): {', '.join(missing)}")
    return [f for f in files if f.exists()]


def extract_pbf(cfg, base, cache_dir):
    """If .osm.pbf extracts are configured, read paths and starts for all hotspots in one pass."""
    files = _extracts(cfg, base)
    if not files:
        return
    todo = {area_key(h, cfg): (bbox_around(h["lat"], h["lon"], h["r_km"] + margin_km(cfg)),
                               bbox_around(h["lat"], h["lon"], h["r_km"]))
            for h in cfg["hotspots"] if not (cache_dir / f"ways_{area_key(h, cfg)}.json").exists()
            or not (cache_dir / f"access_{area_key(h, cfg)}.v{caraccess.VERSION}").exists()}
    # areas cached before scenery was added get their scenery pass on their own
    scenic_todo = {area_key(h, cfg): bbox_around(h["lat"], h["lon"], h["r_km"] + margin_km(cfg))
                   for h in cfg["hotspots"]
                   if not (cache_dir / f"scenic_{area_key(h, cfg)}.json").exists()}
    if not todo and not scenic_todo:
        return
    from .pbf import extract
    t0 = time.time()
    if todo:
        print(f"Reading {len(files)} map extracts for {len(todo)} areas...")
        extract(files, todo, cache_dir)
        print(f"  done in {time.time() - t0:.0f}s")
    if scenic_todo:
        print(f"Reading scenery (woods, heath, water) from {len(files)} extracts...")
        t0 = time.time()
        scenery.extract(files, scenic_todo, cache_dir)
        print(f"  done in {time.time() - t0:.0f}s")


def run(cfg_path, only=None, shard=None, search_only=False):
    cfg = load_cfg(cfg_path)
    base = Path(cfg_path).resolve().parent
    cache_dir = base / cfg["cache_dir"]
    out_dir = base / cfg["out_dir"]
    cache_dir.mkdir(exist_ok=True)
    out_dir.mkdir(exist_ok=True)
    if cfg.get("auto_hotspots"):
        # areas found from the terrain come first; hand-written ones may be added after them
        cfg["hotspots"] = auto_hotspots(cfg, base, cache_dir) + cfg.get("hotspots", [])
    workers = cfg["search"]["workers"] or os.cpu_count()
    pool_path = cache_dir / "candidates.pkl"
    # loops are stored per area *and* settings fingerprint, so several profiles
    # (for example config.yaml and catalogue.yaml) keep their own results side by side
    pool_all = load_pool(pool_path)
    extract_pbf(cfg, base, cache_dir)
    for i, h in enumerate(cfg["hotspots"]):
        if only and only.lower() not in h["name"].lower():
            continue
        if shard and i % shard[1] != shard[0]:
            continue    # another cloud job searches this area (cities.yml runs areas side by side)
        name = h["name"]
        print(f"== {name}")
        fp = search_fp(h, cfg)
        cached = pool_all.get(f"{name}|{fp}")
        if cached is not None:
            print(f"  {len(cached)} candidates cached")
            continue
        try:
            net, starts = prepare(h, cfg, cache_dir)
        except TooUrban as e:
            print(f"  left out: {e}")
            pool_all[f"{name}|{fp}"] = []
            continue
        except RuntimeError as e:
            # one area's data failing (an elevation service down) must not stop the others;
            # nothing is cached for it, so the next run tries it again
            print(f"  skipped this run: {e}")
            continue
        print(f"  {len(starts)} start points: " + ", ".join(
            f"{s['name']} ({s['kind']}, {s['drive_min'] and round(s['drive_min'])} min)" for s in starts))
        if not starts:
            pool_all[f"{name}|{fp}"] = []
            continue
        t0 = time.time()
        if cfg["search"].get("engine", "python") == "rust":
            results = rust_search(net, starts, cfg, cache_dir, workers)
        else:
            jobs = [(s, 1000 + i) for i, s in enumerate(starts)]
            with Pool(min(workers, len(jobs)), initializer=_init, initargs=(net, cfg)) as p:
                results = p.map(_work, jobs)
        cands = []
        for res in results:
            for r in res:
                lat, lon = net.proj.inv(r["xy"][:, 0], r["xy"][:, 1])
                cands.append({
                    "region": name, "score": r["score"], "metrics": r["metrics"],
                    "start": {k: v for k, v in r["start"].items() if k != "node"},
                    "lat": lat, "lon": lon, "ele": r["ele"],
                })
        print(f"  {len(cands)} feasible candidates in {time.time() - t0:.0f}s")
        pool_all[f"{name}|{fp}"] = cands
        pool_path.write_bytes(pickle.dumps(pool_all))
    if search_only:
        return
    # only areas still in config.yaml, searched with the current settings, are listed
    current = {}
    for h in cfg["hotspots"]:
        c = pool_all.get(f"{h['name']}|{search_fp(h, cfg)}")
        if c is not None:
            current[h["name"]] = c
    export(cfg, current, out_dir)


def export_graphs(cfg_path, only=None):
    """Write each area's path network as a .hhg file for the Rust/WebAssembly search (core/)."""
    from . import graphbin
    cfg = load_cfg(cfg_path)
    base = Path(cfg_path).resolve().parent
    cache_dir = base / cfg["cache_dir"]
    out = base / cfg["out_dir"] / "graphs"
    cache_dir.mkdir(exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    if cfg.get("auto_hotspots"):
        cfg["hotspots"] = auto_hotspots(cfg, base, cache_dir) + cfg.get("hotspots", [])
    extract_pbf(cfg, base, cache_dir)
    for h in cfg["hotspots"]:
        if only and only.lower() not in h["name"].lower():
            continue
        net, starts = prepare(h, cfg, cache_dir)
        path = out / f"{slug(h['name'])}.hhg"
        graphbin.write(net, starts, path)
        print(f"  {h['name']}: {path} ({path.stat().st_size // 1024} KB, {len(starts)} starts)")


def load_pool(pool_path):
    pool = pickle.loads(pool_path.read_bytes()) if pool_path.exists() else {}
    for k in [k for k, v in pool.items() if isinstance(v, dict) and "fp" in v]:
        v = pool.pop(k)                      # older layout: one entry per area name
        pool[f"{k}|{v['fp']}"] = v["cands"]
    return pool


def write_basemap(cfg, chosen, out_dir):
    from . import basemap
    base = Path(cfg["_base"])
    cache_dir = base / cfg["cache_dir"]
    bdir = out_dir / "basemap"
    bdir.mkdir(exist_ok=True)
    bounds = {}
    for c in chosen:
        k = slug(c["region"])
        b = (float(c["lat"].min()), float(c["lon"].min()), float(c["lat"].max()), float(c["lon"].max()))
        if k in bounds:
            o = bounds[k]
            b = (min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]))
        bounds[k] = b
    pad = 1.5
    for k, (s, w, n, e) in bounds.items():
        dlat = pad * KM_LAT
        dlon = pad / (111.32 * math.cos(math.radians((s + n) / 2)))
        bounds[k] = (round(s - dlat, 4), round(w - dlon, 4), round(n + dlat, 4), round(e + dlon, 4))
    files = _extracts(cfg, base)
    print("Building background map...")
    cover = basemap.extract_cover(files, bounds, cache_dir / "landcover.json") if files else {}
    hot = {slug(h["name"]): h for h in cfg["hotspots"]}
    akey = {slug(h["name"]): area_key(h, cfg) for h in cfg["hotspots"]}
    for k, b in bounds.items():
        h = hot[k]
        jpg = bdir / f"{k}.jpg"
        rasters = [make_raster(p, cache_dir, res=cfg["dem_resolution_m"]) for p in h["dem"]]
        dem = DEM(rasters)
        dem.ensure_bbox(b)
        meta = basemap.render_image(k, b, dem, cover.get(k, {}), jpg)
        if not net_path(h, cfg, cache_dir).exists():   # candidates came from a cache, the network didn't
            prepare(h, cfg, cache_dir)
        net, _ = pickle.loads(net_path(h, cfg, cache_dir).read_bytes())
        pfile = cache_dir / f"places_{akey[k]}.json"
        places = json.loads(pfile.read_text()) if pfile.exists() else []
        basemap.write_area_js(bdir / f"{k}.js", k, b, basemap.path_layer(net, b), places, meta)
        print(f"  {h['name']}: {jpg.stat().st_size // 1024} KB image, "
              f"{(bdir / f'{k}.js').stat().st_size // 1024} KB paths")
    for f in bdir.iterdir():
        if f.stem not in bounds and f.name != "areas.js":
            f.unlink()
    (bdir / "areas.js").write_text(
        "window.HH_AREAS=" + json.dumps({k: [[b[0], b[1]], [b[2], b[3]]] for k, b in bounds.items()}) + ";\n")


def export(cfg, pool_all, out_dir):
    cands = [c for cs in pool_all.values() for c in cs]
    for c in cands:
        c["cells"] = cells_of(np.column_stack([c["lat"], c["lon"]]))
    # apply the paved cap before picking, so a loop that fails it cannot block
    # a passing alternative from the same area
    cap = cfg["constraints"]["max_paved_frac"]
    chosen = pick([c for c in cands if c["metrics"]["paved_frac"] <= cap + 1e-9], cfg)
    for f in out_dir.glob("*.gpx"):
        f.unlink()
    index = []
    for i, c in enumerate(chosen, 1):
        m = c["metrics"]
        name = f"{c['region']}: {m['km']:.1f} km, {m['gain']:.0f} m"
        fname = f"{i:02d}-{slug(c['region'])}-{m['km']:.0f}km-{m['gain']:.0f}m.gpx"
        desc = (f"{m['km']:.1f} km, {m['gain']:.0f} m gain ({m['gain_per_km']:.0f} m/km), "
                f"{m['paved_frac'] * 100:.0f}% paved. Start: {c['start']['name']} "
                f"({c['start']['kind']}).")
        # every third point (~15 m) plus the bends, so the GPX follows the paths (keep_shape)
        proj = LocalProj(float(np.mean(c["lat"])), float(np.mean(c["lon"])))
        xy = np.column_stack(proj.fwd(np.asarray(c["lat"]), np.asarray(c["lon"])))
        g, p = keep_shape(xy, 1.0, 3), keep_shape(xy, 1.0, 4)
        lat, lon, ele = np.asarray(c["lat"]), np.asarray(c["lon"]), np.asarray(c["ele"])
        write_gpx(out_dir / fname, name, desc, lat[g], lon[g], ele[g])
        index.append({
            "name": c["region"], "file": fname, "km": m["km"], "gain": m["gain"],
            "gain_per_km": m["gain_per_km"], "paved_frac": m["paved_frac"],
            "start": f"{c['start']['name']} ({c['start']['kind']})",
            "start_ll": [round(c["start"]["lat"], 5), round(c["start"]["lon"], 5)],
            "drive_min": c["start"].get("drive_min"),
            "path": [[round(float(a), 6), round(float(b), 6)] for a, b in zip(lat[p], lon[p])],
            "ele": [round(float(z)) for z in c["ele"][::8]],
        })
    write_basemap(cfg, chosen, out_dir)
    gdir = out_dir / "gpx"
    gdir.mkdir(exist_ok=True)
    for f in gdir.glob("*.js"):
        f.unlink()
    for r in index:
        txt = (out_dir / r["file"]).read_text()
        (gdir / (r["file"] + ".js")).write_text(f"window.HH_GPX({json.dumps(r['file'])},{json.dumps(txt)});\n")
        r["area"] = slug(r["name"])
    c = cfg["constraints"]
    write_index(out_dir / "index.html", index, {
        "title": cfg.get("title", "Hilly loops"),
        "subtitle": (f"{c['min_km']:g}–{c['max_km']:g} km loops, at most {c['max_paved_frac'] * 100:g}% paved, "
                     "no section walked twice. Numbers rank the loops by score and match the pins on the map.")})
    bundle_index(out_dir / "index.html")  # one file to open anywhere, phones included
    print(f"\nWrote {len(chosen)} routes to {out_dir}")
    for r in index:
        print(f"  {r['file']}  {r['gain_per_km']:.0f} m/km, {r['paved_frac'] * 100:.0f}% paved, {r['start']}")


def reshape(routes_js, pool_paths):
    """Redraw the published loops in routes.js (and their GPX) from the candidate pools, keeping
    the list as it is: same loops, numbers, names and figures; only the drawn line changes."""
    import pickle
    cands = []
    for pp in pool_paths:
        cands += [c for cs in pickle.loads(Path(pp).read_bytes()).values() for c in cs]
    p = Path(routes_js)
    head, body = p.read_text().split("=", 1)
    routes = json.loads(body.rstrip().rstrip(";"))
    gdir = p.parent / "gpx"
    # the same loop: the figures in routes.js are the candidate's own, unrounded
    hits = [[c for c in cands if abs(c["metrics"]["km"] - r["km"]) < 1e-6
             and abs(c["metrics"]["gain"] - r["gain"]) < 1e-6
             and [round(c["start"]["lat"], 5), round(c["start"]["lon"], 5)] == r["start_ll"]]
            for r in routes]
    missing = [r["file"] for r, h in zip(routes, hits) if not h]
    if missing:   # change nothing rather than redraw part of a list
        print(f"not in the pools, nothing changed: {', '.join(missing)}")
        return missing
    for r, hit in zip(routes, hits):
        c, m = hit[0], hit[0]["metrics"]
        lat, lon, ele = np.asarray(c["lat"]), np.asarray(c["lon"]), np.asarray(c["ele"])
        proj = LocalProj(float(lat.mean()), float(lon.mean()))
        xy = np.column_stack(proj.fwd(lat, lon))
        g, k = keep_shape(xy, 1.0, 3), keep_shape(xy, 1.0, 4)
        r["path"] = [[round(float(a), 6), round(float(b), 6)] for a, b in zip(lat[k], lon[k])]
        name = f"{c['region']}: {m['km']:.1f} km, {m['gain']:.0f} m"
        desc = (f"{m['km']:.1f} km, {m['gain']:.0f} m gain ({m['gain_per_km']:.0f} m/km), "
                f"{m['paved_frac'] * 100:.0f}% paved. Start: {c['start']['name']} "
                f"({c['start']['kind']}).")
        tmp = p.parent / r["file"]
        write_gpx(tmp, name, desc, lat[g], lon[g], ele[g])
        (gdir / (r["file"] + ".js")).write_text(
            f"window.HH_GPX({json.dumps(r['file'])},{json.dumps(tmp.read_text())});\n")
        tmp.unlink()
    p.write_text(head + "=" + json.dumps(routes, separators=(",", ":")) + ";\n")
    print(f"redrew {len(routes)} loops in {p}")
    return missing


# ---- scoring an existing GPX ------------------------------------------------------
def read_gpx(path):
    root = ET.parse(path).getroot()
    ns = {"g": root.tag.split("}")[0].strip("{")}
    pts = root.findall(".//g:trkpt", ns) or root.findall(".//g:rtept", ns)
    lat = np.array([float(p.get("lat")) for p in pts])
    lon = np.array([float(p.get("lon")) for p in pts])
    ele = np.array([float(p.find("g:ele", ns).text) for p in pts])
    return lat, lon, ele


def score_gpx(cfg_path, path):
    cfg = load_cfg(cfg_path)
    lat, lon, ele = read_gpx(path)
    proj = LocalProj(lat.mean(), lon.mean())
    x, y = proj.fwd(lat, lon)
    xy = np.column_stack([x, y])
    seg = np.hypot(*np.diff(xy, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    rs, _ = resample(xy, 5.0)
    rcum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(rs, axis=0).T))])
    rele = np.interp(rcum, cum, ele)
    m = metrics(rs, rele, 0.0, cfg)
    # scenery: use the cached woods/heath/water areas of the first hotspot that covers the route
    lat0, lon0 = float(lat.mean()), float(lon.mean())
    base = Path(cfg_path).resolve().parent / cfg["cache_dir"]
    if cfg.get("auto_hotspots"):
        # the same areas run() uses; scan results are cached, so this is quick after a run
        root = Path(cfg_path).resolve().parent
        cfg["hotspots"] = auto_hotspots(cfg, root, base) + cfg.get("hotspots", [])
    for h in cfg.get("hotspots", []):
        if abs(h["lat"] - lat0) < 0.12 and abs(h["lon"] - lon0) < 0.2:
            polys = scenery.load_polygons(base / f"scenic_{area_key(h, cfg)}.json")
            if polys:
                rlat, rlon = proj.inv(rs[:, 0], rs[:, 1])
                m["scenic_km"] = scenery.scenic_share(rlon, rlat, polys) * m["km"]
            break
    from .route import score
    m["score_excl_paved"] = score(m, 0, cfg)
    for k, v in m.items():
        print(f"  {k:18s} {v:.2f}" if isinstance(v, float) else f"  {k:18s} {v}")


def fetch(cfg_path):
    """Download the Geofabrik extracts listed under geofabrik in config.yaml."""
    from .pbf import download
    cfg = load_cfg(cfg_path)
    base = Path(cfg["_base"])
    for region, dest in cfg.get("geofabrik", {}).items():
        target = base / dest
        if target.exists():
            print(f"  {dest} already there")
            continue
        print(f"  downloading {region} ...")
        for attempt in range(5):   # Geofabrik drops connections now and then; downloads resume
            try:
                f = download(region, base / cfg["cache_dir"])
                break
            except requests.RequestException as e:
                if attempt == 4:
                    raise
                print(f"  {e.__class__.__name__}, retrying in {30 * (attempt + 1)} s")
                time.sleep(30 * (attempt + 1))
        target.parent.mkdir(parents=True, exist_ok=True)
        f.replace(target)
    print("done")


def scan_areas(cfg_path):
    """Print the automatically found areas, and how the hand-picked ones (if the profile
    lists them under auto_hotspots.reference) would have fared against them."""
    cfg = load_cfg(cfg_path)
    base = Path(cfg_path).resolve().parent
    cache_dir = base / cfg["cache_dir"]
    cache_dir.mkdir(exist_ok=True)
    if not cfg.get("auto_hotspots"):
        print("no auto_hotspots in this profile; areas are the hand-picked ones")
        return
    hot, info = detect(cfg, base, cache_dir)
    print(f"{len(hot)} areas; grid {info['grid']}, {info['eligible_cells']} eligible cells")
    for h in hot:
        print(f"  {h['relief_m']:>4} m  {h['lat']:.3f} {h['lon']:.3f}  "
              f"station {h['station_km']} km  home {h['home_km']} km  {h['name']}")
    ref = cfg.get("auto_hotspots", {}).get("reference", [])
    if ref:
        print("hand-picked areas:")
        for name, km, found in check(hot, ref):
            print(f"  {'found' if found else 'MISSED':6} {name} (nearest centre {km:.1f} km)")


def main():
    ap = argparse.ArgumentParser(prog="hillhike")
    sub = ap.add_subparsers(dest="cmd", required=True)
    fe = sub.add_parser("fetch", help="download the OpenStreetMap extracts listed in config.yaml")
    fe.add_argument("--config", default="config.yaml")
    r = sub.add_parser("run")
    r.add_argument("--config", default="config.yaml")
    r.add_argument("--only", help="only hotspots whose name contains this text")
    r.add_argument("--shard", help="k/n: only every n-th area, starting at area k (0-based)")
    r.add_argument("--search-only", action="store_true", help="search and cache, don't export")
    mg = sub.add_parser("merge", help="merge candidate pools (candidates.pkl) from sharded runs")
    mg.add_argument("--config", default="config.yaml")
    mg.add_argument("pools", nargs="+")
    sn = sub.add_parser("scan", help="list the hilly areas found from the terrain")
    sn.add_argument("--config", default="london.yaml")
    gr = sub.add_parser("graph", help="write each area's path network for the Rust search (core/)")
    gr.add_argument("--config", default="config.yaml")
    gr.add_argument("--only", help="only hotspots whose name contains this text")
    tl = sub.add_parser("tiles", help="write the network tiles for the search on the phone")
    tl.add_argument("--config", default="london.yaml")
    tl.add_argument("--out", help="output folder (default: site/tiles/<tiles.name>)")
    su = sub.add_parser("surface", help="add the surface per stretch to each loop in routes.js")
    su.add_argument("--config", default="config.yaml")
    su.add_argument("--routes", help="routes.js to annotate (default: out_dir/routes.js)")
    rs = sub.add_parser("reshape", help="redraw the published loops from the candidate pools (same list)")
    rs.add_argument("routes", help="site/<city>-src/routes.js")
    rs.add_argument("pools", nargs="+", help="candidates.pkl files")
    sn = sub.add_parser("snap", help="redraw the published loops on the map paths (no pools needed)")
    sn.add_argument("--config", default="config.yaml")
    sn.add_argument("routes", help="site/<city>-src/routes.js")
    sc = sub.add_parser("score")
    sc.add_argument("gpx")
    sc.add_argument("--config", default="config.yaml")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.config)
    elif a.cmd == "run":
        shard = tuple(int(x) for x in a.shard.split("/")) if a.shard else None
        run(a.config, a.only, shard, a.search_only)
    elif a.cmd == "merge":
        cfg = load_cfg(a.config)
        pool_path = Path(a.config).resolve().parent / cfg["cache_dir"] / "candidates.pkl"
        pool_path.parent.mkdir(exist_ok=True)
        pool = load_pool(pool_path)
        for f in a.pools:
            pool.update(load_pool(Path(f)))
        pool_path.write_bytes(pickle.dumps(pool))
        print(f"{len(pool)} area pools in {pool_path}")
    elif a.cmd == "graph":
        export_graphs(a.config, a.only)
    elif a.cmd == "tiles":
        from . import tiles
        cfg = load_cfg(a.config)
        base = Path(a.config).resolve().parent
        cache_dir = base / cfg["cache_dir"]
        cache_dir.mkdir(exist_ok=True)
        tiles.build(cfg, cache_dir, a.out or base / "site" / "tiles" / cfg["tiles"]["name"])
    elif a.cmd == "reshape":
        sys.exit(1 if reshape(a.routes, a.pools) else 0)
    elif a.cmd == "snap":
        from .snap import reshape_file
        cfg = load_cfg(a.config)
        base = Path(a.config).resolve().parent
        reshape_file(a.routes, [base / f for f in cfg["pbf_files"] if (base / f).exists()])
    elif a.cmd == "scan":
        scan_areas(a.config)
    elif a.cmd == "surface":
        from .surface import annotate_file, paved_share
        cfg = load_cfg(a.config)
        base = Path(a.config).resolve().parent
        files = [base / f for f in cfg["pbf_files"] if (base / f).exists()]
        routes = annotate_file(a.routes or base / cfg["out_dir"] / "routes.js", files, cfg["surface_weights"])
        for r in routes:
            if r.get("surface"):
                print(f"  {r['file']}: paved {r['paved_frac']:.0%} in the search, "
                      f"{paved_share(r):.0%} from the runs, {len(r['surface'])} runs")
            else:
                print(f"  {r['file']}: no surface (the loop leaves the extracts read)")
    else:
        score_gpx(a.config, a.gpx)


if __name__ == "__main__":
    main()
