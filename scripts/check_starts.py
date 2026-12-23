"""List published loops whose car park start fails the car-access rule (hillhike/caraccess.py).

python scripts/check_starts.py <profile.yaml> [site/<city>-src/routes.js ...]
Reads the profile's .osm.pbf extracts once; prints one line per failing loop and writes
out/starts_check_<city>.json.
"""
import json
import sys
from pathlib import Path

import osmium
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hillhike.caraccess import CarAccess  # noqa: E402


def main():
    prof = Path(sys.argv[1])
    cfg = yaml.safe_load(prof.read_text())
    city = prof.stem if prof.stem != "config" else "arnhem"
    routes = [Path(p) for p in sys.argv[2:]] or [Path(f"site/{city}-src/routes.js")]
    loops = []
    for r in routes:
        if r.exists():
            loops += json.loads(r.read_text().split("=", 1)[1].rstrip().rstrip(";"))
    pts = [l["start_ll"] for l in loops if "(parking)" in l.get("start", "")]
    if not pts:
        print(f"{city}: no car park starts"); return
    boxes = [(la - .15, lo - .2, la + .15, lo + .2) for la, lo in pts]
    car = CarAccess(boxes)
    base = prof.resolve().parent
    for f in cfg.get("pbf_files", []):
        path = base / f
        if not path.exists():
            print(f"  missing extract {f}"); continue
        fp = osmium.FileProcessor(str(path)).with_locations().with_filter(osmium.filter.KeyFilter("highway"))
        for o in fp:
            tags = dict(o.tags)
            if o.is_node():
                car.add_node(tags, o.location.lat, o.location.lon)
            elif o.is_way():
                c = [(n.ref, n.lat, n.lon) for n in o.nodes if n.location.valid()]
                car.add_way(tags, c)
    bad = []
    for l in loops:
        if "(parking)" not in l.get("start", ""):
            continue
        why = car.reason(*l["start_ll"])
        if why:
            bad.append({"name": l["name"], "file": l["file"], "start": l["start"],
                        "start_ll": l["start_ll"], "why": why})
            print(f"{city}: {l['name']} ({l['file']}) starts at {l['start']} {l['start_ll']}: {why}")
    print(f"{city}: {len(bad)} of {len(loops)} loops fail")
    Path("out").mkdir(exist_ok=True)
    Path(f"out/starts_check_{city}.json").write_text(json.dumps(bad, indent=1))


main()
