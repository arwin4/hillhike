"""Overnight places (hotels, hostels, guest houses) from the same .osm.pbf extracts.

A two-day loop needs a bed at its halfway point, so these are read in one extra pass, stored
as lat/lon points per area, and matched against the route. Nodes and building areas are both
kept (an area counts at the mean of its outer ring).
"""
import json
from pathlib import Path

# Bump when the extraction changes, so cached lists are rebuilt.
LODGING_VERSION = 2   # 2: alpine huts, chalets and campsites added

LODGING = ("hotel", "hostel", "guest_house", "motel", "alpine_hut", "chalet", "camp_site")


def is_lodging(tags):
    return tags.get("tourism") in LODGING


def extract(pbf_files, boxes, out_dir):
    """boxes: {key: ways_bbox as (south, west, north, east)}. Writes lodging_<key>.json."""
    from osmium import FileProcessor
    from osmium.filter import KeyFilter

    found = {k: [] for k in boxes}
    seen = {k: set() for k in boxes}
    for path in pbf_files:
        fp = FileProcessor(str(path)).with_areas().with_filter(KeyFilter("tourism"))
        for o in fp:
            tags = dict(o.tags)
            if not is_lodging(tags):
                continue
            if o.is_node():
                lat, lon = o.location.lat, o.location.lon
            elif o.is_area():
                rings = list(o.outer_rings())
                if not rings:
                    continue
                pts = [(n.lat, n.lon) for n in rings[0]]
                lat = sum(p[0] for p in pts) / len(pts)
                lon = sum(p[1] for p in pts) / len(pts)
            else:
                continue          # an open way is not a building or a place to stay
            name = tags.get("name", tags["tourism"])
            for k, b in boxes.items():
                if b[0] <= lat <= b[2] and b[1] <= lon <= b[3]:
                    key = (round(lat, 4), round(lon, 4), name)
                    if key in seen[k]:
                        continue
                    seen[k].add(key)
                    found[k].append({"lat": round(lat, 6), "lon": round(lon, 6),
                                     "name": name, "kind": tags["tourism"]})
    out_dir = Path(out_dir)
    for k in boxes:
        (out_dir / f"lodging_{k}_v{LODGING_VERSION}.json").write_text(json.dumps(found[k]))


def load(path):
    """The lodgings written for one area (empty list if the file is missing)."""
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else []
