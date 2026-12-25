"""Trial quality ranking for one site's loops (see hillhike/quality.py).

  python scripts/rank_quality.py site/arnhem-src/routes.js extras.json out.json [areas,without,extras]

Also writes site/<area>-src/quality.json (score and two short reasons per loop), which
scripts/export_web_data.py adds to the loops as "q" and "qwhy". Pass "-" for extras.json
when no OpenStreetMap extract is at hand: the extras part is then left out.

extras.json: OSM extras as {"lat": [...], "lon": [...], "kind": [...], "name": [...]}.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hillhike import quality, route  # noqa: E402
from scripts.export_web_data import read_js_json  # noqa: E402


def main(routes_js, extras_json, out_json, no_extras="", config="config.yaml"):
    no_extras = set(filter(None, no_extras.split(",")))  # areas the OSM extracts do not cover
    routes = read_js_json(Path(routes_js))
    cfg = yaml.safe_load(Path(config).read_text())
    ex = json.loads(Path(extras_json).read_text()) if extras_json != "-" else None
    if ex:
        ex = {k: np.asarray(v) for k, v in ex.items()}
    pts = np.concatenate([np.asarray(r["path"]) for r in routes])
    pad = 0.06
    bbox = (pts[:, 0].min() - pad, pts[:, 1].min() - pad, pts[:, 0].max() + pad, pts[:, 1].max() + pad)
    wc, wg = quality.read_mosaic(quality.WC_URL, 3, bbox)
    dsm, dg = quality.read_mosaic(quality.DSM_URL, 1, bbox)
    out = []
    for i, r in enumerate(routes):
        p = np.asarray(r["path"])
        lat0 = p[:, 0].mean()
        xy = np.c_[np.radians(p[:, 1]) * quality.R * math.cos(math.radians(lat0)), np.radians(p[:, 0]) * quality.R]
        cum = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        mt = route.metrics(xy, quality.ele_at(r["ele"], cum / cum[-1]), 0.0, cfg)
        parts, facts = quality.assess(r, wc, wg, dsm, dg, None if r["area"] in no_extras else ex, mt)
        out.append({"i": i + 1, "area": r["area"], "name": r.get("name"), "start": r.get("start"),
                    "km": r["km"], "gain_per_km": r["gain_per_km"], "score": quality.score(parts),
                    "parts": parts, "facts": facts})
        print(f'{i+1:2d} {r["area"][:22]:22s} {r["km"]:5.1f} km  {quality.score(parts):5.1f}  '
              + " ".join(f"{k[:3]}={v if v is None else round(v, 2)}" for k, v in parts.items()), flush=True)
    Path(out_json).write_text(json.dumps(out, indent=1))
    # compact copy next to routes.js for scripts/export_web_data.py
    mean = {k: np.mean([o["parts"][k] for o in out if o["parts"][k] is not None] or [np.nan])
            for k in quality.WEIGHTS}
    # keyed by GPX file, which names the loop's region, length and climbing: after a rebuild a
    # stale entry matches no loop and is dropped, instead of landing on whichever loop took its number
    compact = [{"file": routes[o["i"] - 1]["file"], "q": round(o["score"], 1),
                "why": quality.reasons(o["parts"], o["facts"], mean)} for o in out]
    (Path(routes_js).parent / "quality.json").write_text(json.dumps(compact, indent=0))


if __name__ == "__main__":
    main(*sys.argv[1:])
