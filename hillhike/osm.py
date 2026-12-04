"""OpenStreetMap download through the Overpass API, with an on-disk cache."""
import hashlib
import json
import time
from pathlib import Path

import requests

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

WALK_HIGHWAYS = (
    "path|footway|track|bridleway|steps|pedestrian|living_street|residential|"
    "unclassified|service|cycleway|tertiary|tertiary_link"
)

USER_AGENT = "hillhike/0.1 (personal hiking route generator)"


def _query(q, cache_file):
    cache_file = Path(cache_file)
    if cache_file.exists():
        return json.loads(cache_file.read_text())
    last_err = None
    for attempt in range(3):
        for url in OVERPASS_ENDPOINTS:
            try:
                r = requests.post(url, data={"data": q}, timeout=300,
                                  headers={"User-Agent": USER_AGENT})
                if r.status_code == 200:
                    data = r.json()
                    cache_file.parent.mkdir(parents=True, exist_ok=True)
                    cache_file.write_text(json.dumps(data))
                    return data
                last_err = f"{url}: HTTP {r.status_code}"
            except (requests.RequestException, ValueError) as e:
                last_err = f"{url}: {e}"
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"Overpass query failed: {last_err}")


def _bbox_str(bbox):
    s, w, n, e = bbox
    return f"{s:.5f},{w:.5f},{n:.5f},{e:.5f}"


def _key(prefix, bbox):
    h = hashlib.sha1(_bbox_str(bbox).encode()).hexdigest()[:10]
    return f"{prefix}_{h}.json"


def fetch_ways(bbox, cache_dir):
    """All walkable ways in bbox (south, west, north, east), with node ids and geometry."""
    q = f"""
[out:json][timeout:280];
way["highway"~"^({WALK_HIGHWAYS})$"]({_bbox_str(bbox)});
out body geom;
"""
    data = _query(q, Path(cache_dir) / _key("ways", bbox))
    return [el for el in data["elements"] if el["type"] == "way"]


def fetch_starts(bbox, cache_dir):
    """Free car parks and railway stations in bbox. Returns list of dicts."""
    b = _bbox_str(bbox)
    q = f"""
[out:json][timeout:120];
(
  nwr["amenity"="parking"]["fee"!="yes"]["access"!~"^(private|no|customers|permit)$"]({b});
  node["railway"~"^(station|halt)$"]({b});
);
out center tags;
"""
    data = _query(q, Path(cache_dir) / _key("starts", bbox))
    out = []
    for el in data["elements"]:
        tags = el.get("tags", {})
        if "lat" in el:
            lat, lon = el["lat"], el["lon"]
        elif "center" in el:
            lat, lon = el["center"]["lat"], el["center"]["lon"]
        else:
            continue
        if tags.get("railway") in ("station", "halt"):
            kind = "station"
            name = tags.get("name", "station")
        else:
            if tags.get("parking") in ("underground", "multi-storey", "rooftop"):
                continue
            kind = "parking"
            name = tags.get("name") or "parking"
        out.append({"lat": lat, "lon": lon, "kind": kind, "name": name,
                    "osm": f"{el['type']}/{el['id']}"})
    return out
