"""Scenery from OpenStreetMap areas: woods, heath, water and nature reserves.

Walking through woods, heath or beside water is what makes a loop worth doing. The areas
come from the same .osm.pbf extracts as the paths (one extra pass), are stored as rings in
lon/lat, and are tested against the sample points of each path edge.
"""
import json
from pathlib import Path

import numpy as np

# Bump when the extraction or the test changes, so cached networks are rebuilt.
SCENERY_VERSION = 1

SCENIC = (("landuse", "forest"), ("natural", "wood"), ("natural", "heath"),
          ("natural", "water"), ("leisure", "nature_reserve"))


def is_scenic(tags):
    return any(tags.get(k) == v for k, v in SCENIC)


def extract(pbf_files, boxes, out_dir):
    """boxes: {key: ways_bbox}. Writes scenic_<key>.json: a list of outer rings as [lon, lat]."""
    from osmium import FileProcessor
    from osmium.filter import KeyFilter

    rings = {k: [] for k in boxes}
    for path in pbf_files:
        fp = FileProcessor(str(path)).with_areas().with_filter(KeyFilter("landuse", "natural", "leisure"))
        for o in fp:
            if not o.is_area() or not is_scenic(dict(o.tags)):
                continue
            for ring in o.outer_rings():
                pts = [(round(n.lon, 5), round(n.lat, 5)) for n in ring]
                if len(pts) < 4:
                    continue
                lons = [p[0] for p in pts]
                lats = [p[1] for p in pts]
                for k, b in boxes.items():
                    # keep rings that touch the area's bounding box
                    if max(lats) >= b[0] and min(lats) <= b[2] and max(lons) >= b[1] and min(lons) <= b[3]:
                        rings[k].append(pts)
    out_dir = Path(out_dir)
    for k in boxes:
        (out_dir / f"scenic_{k}.json").write_text(json.dumps(rings[k]))


def load_polygons(path):
    """Shapely geometries for the rings in a scenic_<key>.json file (empty if missing)."""
    path = Path(path)
    if not path.exists():
        return []
    from shapely import make_valid
    from shapely.geometry import Polygon
    out = []
    for ring in json.loads(path.read_text()):
        if len(ring) < 4:
            continue
        p = Polygon(ring)
        if not p.is_valid:
            p = make_valid(p)
        if not p.is_empty:
            out.append(p)
    return out


def inside_mask(lon, lat, polygons):
    """Boolean array: which points lie inside any of the polygons (lon/lat degrees)."""
    lon = np.asarray(lon, dtype=float)
    lat = np.asarray(lat, dtype=float)
    mask = np.zeros(len(lon), dtype=bool)
    if not polygons or len(lon) == 0:
        return mask
    import shapely
    from shapely.strtree import STRtree
    tree = STRtree(polygons)
    pts = shapely.points(lon, lat)
    hit_pts, _ = tree.query(pts, predicate="within")
    mask[hit_pts] = True
    return mask


def scenic_share(lon, lat, polygons):
    """Share of the given (evenly spaced) points that lie in scenic areas."""
    if len(lon) == 0:
        return 0.0
    return float(inside_mask(lon, lat, polygons).mean())
