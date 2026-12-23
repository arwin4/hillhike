"""Read paths and start points from Geofabrik .osm.pbf extracts.

One pass over each file serves every hotspot; results are written in the same
shape as Overpass output so the rest of the pipeline does not care where the
data came from.
"""
import json
import os
from pathlib import Path

import osmium
import requests

from .caraccess import VERSION as ACCESS_VERSION, CarAccess
from .osm import USER_AGENT, WALK_HIGHWAYS

GEOFABRIK = "https://download.geofabrik.de/"
WALK = set(WALK_HIGHWAYS.split("|"))
PLACES = {"town", "village", "hamlet", "suburb", "neighbourhood", "locality", "isolated_dwelling"}
PARKING_SKIP = {"underground", "multi-storey", "rooftop"}


def _ipv4_only():
    # GitHub's runners sometimes resolve Geofabrik to IPv6 and fail with "Network is
    # unreachable" (errno 101) on every retry; IPv4 works
    import socket
    import urllib3.util.connection as uc
    uc.allowed_gai_family = lambda: socket.AF_INET


def mirror_tag(day=None):
    """This week's copy of the extracts: one GitHub release per ISO week."""
    import datetime
    y, w, _ = (day or datetime.date.today()).isocalendar()
    return f"osm-{y}w{w:02d}"


def _from_mirror(name, dest):
    # Cloud builds share one copy of each extract per week (a release on HILLHIKE_OSM_MIRROR,
    # "owner/repo"), so Geofabrik serves each file once, not once per job
    repo = os.environ.get("HILLHIKE_OSM_MIRROR")
    if not repo:
        return False
    url = f"https://github.com/{repo}/releases/download/{mirror_tag()}/{name}"
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            if r.status_code != 200:
                return False
            tmp = dest.with_suffix(".mirror")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        tmp.rename(dest)
        print(f"  {name} from this week's mirror")
        return True
    except requests.RequestException:
        return False


def _to_mirror(path, name):
    repo = os.environ.get("HILLHIKE_OSM_MIRROR")
    if not repo or not os.environ.get("HILLHIKE_OSM_MIRROR_UPLOAD"):
        return
    import shutil
    import subprocess
    tag = mirror_tag()
    up = path.with_name(name)
    if up != path:
        shutil.copyfile(path, up)
    subprocess.run(["gh", "release", "create", tag, "-R", repo, "--title", f"OSM extracts {tag}",
                    "--notes", "Geofabrik extracts shared by the cloud builds this week.",
                    "--prerelease"], capture_output=True)
    r = subprocess.run(["gh", "release", "upload", tag, str(up), "-R", repo], capture_output=True)
    print(f"  {name} {'added to' if r.returncode == 0 else 'not added to'} the mirror")
    if up != path:
        up.unlink()


def download(region_path, cache_dir):
    """region_path like 'europe/netherlands/gelderland'. Returns local file path."""
    name = region_path.replace("/", "_") + "-latest.osm.pbf"
    dest = Path(cache_dir) / "pbf" / name
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    if _from_mirror(name, dest):
        return dest
    _ipv4_only()
    url = f"{GEOFABRIK}{region_path}-latest.osm.pbf"
    tmp = dest.with_suffix(".part")
    have = tmp.stat().st_size if tmp.exists() else 0
    headers = {"User-Agent": USER_AGENT}
    if have:
        headers["Range"] = f"bytes={have}-"
    with requests.get(url, stream=True, timeout=60, headers=headers) as r:
        r.raise_for_status()
        mode = "ab" if r.status_code == 206 else "wb"
        with open(tmp, mode) as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.rename(dest)
    _to_mirror(dest, name)
    return dest


def _in(b, lat, lon):
    return b[0] <= lat <= b[2] and b[1] <= lon <= b[3]


def extract(pbf_files, boxes, out_dir):
    """boxes: {key: (ways_bbox, starts_bbox)}. Writes ways_<key>.json and starts_<key>.json."""
    ways = {k: {} for k in boxes}
    starts = {k: {} for k in boxes}
    places = {k: [] for k in boxes}
    # car roads 15 km around each start box: enough network to tell a town road from a rest area
    car = CarAccess([(sb[0] - .15, sb[1] - .2, sb[2] + .15, sb[3] + .2) for _, sb in boxes.values()])
    for path in pbf_files:
        fp = (osmium.FileProcessor(str(path))
              .with_locations()
              .with_filter(osmium.filter.KeyFilter("highway", "amenity", "railway", "place")))
        for o in fp:
            tags = dict(o.tags)
            if o.is_node():
                car.add_node(tags, o.location.lat, o.location.lon)
                if tags.get("place") in PLACES and "name" in tags:
                    lat, lon = o.location.lat, o.location.lon
                    for k, (_, sb) in boxes.items():
                        if _in((sb[0] - .03, sb[1] - .05, sb[2] + .03, sb[3] + .05), lat, lon):
                            places[k].append({"lat": lat, "lon": lon, "name": tags["name"],
                                              "place": tags["place"]})
                if _is_train_station(tags) or _is_free_parking(tags):
                    lat, lon = o.location.lat, o.location.lon
                    for k, (_, sb) in boxes.items():
                        if _in(sb, lat, lon):
                            starts[k][f"node/{o.id}"] = _start(tags, lat, lon, f"node/{o.id}")
                continue
            if not o.is_way():
                continue
            try:
                coords = [(n.ref, n.lat, n.lon) for n in o.nodes]
            except osmium.InvalidLocationError:
                coords = [(n.ref, n.lat, n.lon) for n in o.nodes if n.location.valid()]
            if len(coords) < 2:
                continue
            car.add_way(tags, coords)
            if tags.get("highway") in WALK:
                for k, (wb, _) in boxes.items():
                    if any(_in(wb, la, lo) for _, la, lo in coords):
                        ways[k][o.id] = {
                            "type": "way", "id": o.id, "tags": tags,
                            "nodes": [c[0] for c in coords],
                            "geometry": [{"lat": la, "lon": lo} for _, la, lo in coords],
                        }
            elif _is_free_parking(tags):
                lat = sum(c[1] for c in coords) / len(coords)
                lon = sum(c[2] for c in coords) / len(coords)
                for k, (_, sb) in boxes.items():
                    if _in(sb, lat, lon):
                        starts[k][f"way/{o.id}"] = _start(tags, lat, lon, f"way/{o.id}")
    out_dir = Path(out_dir)
    for k in boxes:
        kept, dropped = car.filter(list(starts[k].values()))
        for d in dropped:
            print(f"    {k}: dropped car park {d['osm']} ({d['why']})")
        (out_dir / f"ways_{k}.json").write_text(json.dumps({"elements": list(ways[k].values())}))
        (out_dir / f"starts_{k}.json").write_text(json.dumps(kept))
        (out_dir / f"access_{k}.v{ACCESS_VERSION}").write_text("")
        (out_dir / f"places_{k}.json").write_text(json.dumps(places[k]))


def _is_train_station(tags):
    return (tags.get("railway") in ("station", "halt")
            and tags.get("usage") != "tourism" and "tourism" not in tags
            and tags.get("railway:preserved") != "yes" and tags.get("station") != "subway")


def _is_free_parking(tags):
    return (tags.get("amenity") == "parking" and tags.get("fee") != "yes"
            and tags.get("access") not in ("private", "no", "customers", "permit")
            and tags.get("parking") not in PARKING_SKIP)


def _start(tags, lat, lon, ref):
    if tags.get("railway") in ("station", "halt"):
        return {"lat": lat, "lon": lon, "kind": "station", "name": tags.get("name", "station"), "osm": ref}
    return {"lat": lat, "lon": lon, "kind": "parking", "name": tags.get("name") or "parking", "osm": ref}
