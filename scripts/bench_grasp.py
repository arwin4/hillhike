"""Compare the default loop construction with the GRASP-leg construction (search.grasp_construct).

Each reference area of the profile (auto_hotspots.reference) is searched from its first few start
points. Every start is searched twice with the same seed, once with the option off and once on,
so the two variants share the network, the start points and the random seed. Reports, per area
and variant: the best feasible score, the mean of each start's best score, the number of feasible
loops, and the search time.

Run from the repository root, for example:
    python3 scripts/bench_grasp.py --config london.yaml --starts 4
Results are written to cache_bench/grasp_bench.json. Networks use cache_bench/, so the normal
caches (cache_london/, cache/) are not touched.
"""
import argparse
import copy
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hillhike import cli  # noqa: E402
from hillhike.search import Searcher  # noqa: E402

_W = {}
VARIANTS = (("default", False), ("grasp", True))


def _init(nets, cfgs):
    _W["nets"], _W["cfgs"] = nets, cfgs


def _work(job):
    area, start, variant, seed = job
    cfg = _W["cfgs"][variant]
    cs = cfg["search"]
    s = Searcher(_W["nets"][area], cfg, seed=seed)
    t0 = time.time()
    res = s.run_start(start["node"], cs["trials_per_start"], cs["improve_iters"])
    scores = sorted((r["score"] for r in res), reverse=True)
    return {"area": area, "start": start["name"], "variant": variant, "seed": seed,
            "feasible": len(scores), "scores": [round(x, 2) for x in scores],
            "seconds": round(time.time() - t0, 1)}


def summarise(rows):
    out = {}
    for area in sorted({r["area"] for r in rows}):
        out[area] = {}
        for name, _ in VARIANTS:
            mine = [r for r in rows if r["area"] == area and r["variant"] == name]
            if not mine:
                continue
            per_start_best = [r["scores"][0] for r in mine if r["scores"]]
            all_scores = [x for r in mine for x in r["scores"]]
            out[area][name] = {
                "starts": len(mine),
                "best": max(per_start_best) if per_start_best else None,
                "mean_best": round(sum(per_start_best) / len(per_start_best), 2) if per_start_best else None,
                "mean_all": round(sum(all_scores) / len(all_scores), 2) if all_scores else None,
                "feasible": sum(r["feasible"] for r in mine),
                "seconds": round(sum(r["seconds"] for r in mine), 1),
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="london.yaml")
    ap.add_argument("--starts", type=int, default=4, help="start points per area")
    ap.add_argument("--areas", default="", help="comma-separated name fragments; default all reference areas")
    ap.add_argument("--seeds", type=int, default=1, help="random seeds per start point")
    ap.add_argument("--trials", type=int, default=None, help="loops built per start (default: config)")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    cfg_path = Path(a.config).resolve()
    base = cfg_path.parent
    cfg = cli.load_cfg(cfg_path)
    cfg["cache_dir"] = "cache_bench"
    cfg["pbf_files"] = [f for f in cfg.get("pbf_files", []) if (base / f).exists()]
    cache = base / cfg["cache_dir"]
    cache.mkdir(exist_ok=True)

    # the reference areas, each as a plain hotspot with the OS Terrain 50 elevation
    wanted = [w.strip().lower() for w in a.areas.split(",") if w.strip()]
    refs = cfg["auto_hotspots"]["reference"]
    hotspots = [{**r, "r_km": 4, "dem": ["os50"], "max_drive_min": None} for r in refs
                if not wanted or any(w in r["name"].lower() for w in wanted)]
    cfg["hotspots"] = hotspots
    cli.extract_pbf(cfg, base, cache)

    nets, starts_by_area, jobs = {}, {}, []
    for h in hotspots:
        net, starts = cli.prepare(h, cfg, cache)
        starts = starts[:a.starts]
        print(f"{h['name']}: {len(starts)} starts: " + ", ".join(s["name"] for s in starts), flush=True)
        if not starts:
            continue
        nets[h["name"]] = net
        starts_by_area[h["name"]] = starts
        for i, st in enumerate(starts):
            for k in range(a.seeds):
                for name, flag in VARIANTS:
                    jobs.append((h["name"], st, flag, 1000 + 100 * k + i))

    cfgs = {}                       # keyed by the flag value, which is what each job carries
    for _, flag in VARIANTS:
        c = copy.deepcopy(cfg)
        c["search"]["grasp_construct"] = flag
        if a.trials:
            c["search"]["trials_per_start"] = a.trials
        cfgs[flag] = c

    t0 = time.time()
    with Pool(min(a.workers, len(jobs)), initializer=_init, initargs=(nets, cfgs)) as p:
        rows = p.map(_work, jobs, chunksize=1)
    wall = time.time() - t0

    summary = summarise([{**r, "variant": "grasp" if r["variant"] else "default"} for r in rows])
    out_path = cache / "grasp_bench.json"
    out_path.write_text(json.dumps({"rows": rows, "summary": summary, "wall_s": round(wall)}, indent=1))

    print(f"\nwall time {wall:.0f}s, {len(jobs)} searches, results in {out_path}")
    print("| area | variant | best | mean of starts' best | mean all feasible | feasible | searches | search s |")
    print("|---|---|---|---|---|---|---|---|")
    for area, v in summary.items():
        for name, _ in VARIANTS:
            if name in v:
                s = v[name]
                print(f"| {area} | {name} | {s['best']} | {s['mean_best']} | {s['mean_all']} | "
                      f"{s['feasible']} | {s['starts']} | {s['seconds']} |")


if __name__ == "__main__":
    main()
