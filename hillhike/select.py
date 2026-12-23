"""Pick a varied final list from the candidate pool."""
import numpy as np

CELL_DEG = 0.0005  # ~50 m


def cells_of(latlon):
    a = np.floor(np.asarray(latlon) / CELL_DEG).astype(int)
    return set(map(tuple, a.tolist()))


def length_class(km, classes):
    for i, (lo, hi) in enumerate(classes):
        if lo <= km <= hi:
            return i
    return None


def pick(cands, cfg):
    """Best loops first, with caps per area, per length band and on overlap. With
    selection.length_classes, each class is ranked on its own and the classes take turns,
    so short loops (which score lower in absolute terms) are not crowded out by long ones."""
    sel = cfg["selection"]
    classes = sel.get("length_classes")
    if not classes:
        return _pick(cands, cfg)
    ref = sel.get("min_score_ref_km")
    queues = [[] for _ in classes]
    for c in sorted(cands, key=lambda c: -c["score"]):
        k = length_class(c["metrics"]["km"], classes)
        if k is None:
            continue
        # the score floor was set for loops of ref km; shorter loops get a proportional floor
        floor = sel.get("min_score")
        if floor is not None and ref and c["score"] < floor * c["metrics"]["km"] / ref:
            continue
        queues[k].append(c)
    chosen, per_cls = [], {}
    per_region = {}
    cap_cls = sel.get("max_per_class", 1)
    progress = True
    while progress and len(chosen) < sel["count"]:
        progress = False
        for k, q in enumerate(queues):
            while q:
                c = q.pop(0)
                if c["metrics"]["gain_per_km"] < sel.get("min_gain_per_km", 0):
                    continue
                if per_region.get(c["region"], 0) >= sel["max_per_region"]:
                    continue
                if per_cls.get((c["region"], k), 0) >= cap_cls:
                    continue
                cc = c["cells"]
                if any(len(cc & o["cells"]) / min(len(cc), len(o["cells"])) > sel["max_overlap"]
                       for o in chosen):
                    continue
                chosen.append(c)
                per_cls[(c["region"], k)] = per_cls.get((c["region"], k), 0) + 1
                per_region[c["region"]] = per_region.get(c["region"], 0) + 1
                progress = True
                break
            if len(chosen) >= sel["count"]:
                break
    return sorted(chosen, key=lambda c: -c["score"])


def _pick(cands, cfg):
    sel = cfg["selection"]
    per_region = {}
    chosen = []
    bands = set()
    free_bands = {h["name"] for h in cfg["hotspots"] if h.get("one_per_band") is False}
    floor = sel.get("min_score")
    for c in sorted(cands, key=lambda c: -c["score"]):
        if floor is not None and c["score"] < floor:
            break
        if c["metrics"]["gain_per_km"] < sel.get("min_gain_per_km", 0):
            continue
        if len(chosen) >= sel["count"]:
            break
        if per_region.get(c["region"], 0) >= sel["max_per_region"]:
            continue
        band = int((c["metrics"]["km"] - cfg["constraints"]["min_km"]) // sel.get("band_km", 5))
        if sel.get("one_per_band", True) and (c["region"], band) in bands and c["region"] not in free_bands:
            continue
        cc = c["cells"]
        if any(len(cc & o["cells"]) / min(len(cc), len(o["cells"])) > sel["max_overlap"]
               for o in chosen):
            continue
        chosen.append(c)
        bands.add((c["region"], band))
        per_region[c["region"]] = per_region.get(c["region"], 0) + 1
    return chosen
