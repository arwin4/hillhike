"""Pick a varied final list from the candidate pool."""
import numpy as np

CELL_DEG = 0.0005  # ~50 m


def cells_of(latlon):
    a = np.floor(np.asarray(latlon) / CELL_DEG).astype(int)
    return set(map(tuple, a.tolist()))


def pick(cands, cfg):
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
