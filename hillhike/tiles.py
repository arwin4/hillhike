"""Network tiles: a whole region's walkable paths, cut into small static files, so a phone
can search loops from any start point (core/, the Rust search compiled to WebAssembly).

Each tile is 0.05 degrees of latitude by 0.08 of longitude (about 5.5 km square at 52 N).
An edge (a path piece between junctions, split exactly as graph.Net.build does) goes in the
tile holding its middle vertex; its two end nodes carry their OSM ids, so the phone joins
edges from neighbouring tiles. Surface class, scenery share and an elevation profile are
baked in here, so the phone needs no elevation service: that matters in the Netherlands and
Germany, where the worldwide terrain tiles are poor (docs/mobile-search.md).

Tile file "HHT1" (gzip-compressed). The header is little-endian; every integer in the
streams is a zigzag LEB128 varint, so the reader has one decoder:
    magic "HHT1", u32 tile row i, u32 tile column j (as signed), u32 nodes, u32 edges,
    then nine byte streams, each a u32 byte length followed by its bytes:
     1. node OSM ids, sorted, as deltas
     2. node latitudes in microdegrees, deltas in id order
     3. node longitudes, the same
     4. per edge: node a index, then node b index as a delta from a
     5. per edge: one byte, bit 0 paved, bits 1-2 surface class (0 unpaved, 1 steps,
        2 paved, 3 busy road); bits 3-4 the surface strip's class (0 earth, 1 gravel,
        2 paved), bit 5 set when that class is a guess, bit 6 set when bits 3-5 are filled
        (tiles from before the strip have it clear), as surface.kind gives them
     6. per edge: one byte, share of the edge in woods, heath, water or reserves, 0-255
     7. per edge: number of inner vertices
     8. inner vertices: lat, lon in microdegrees, deltas from the previous
        point, starting at node a (node b closes the line)
     9. per edge: number of elevation values (evenly spaced from a to b, about 10 m
        apart); then, edge after edge, the values in decimetres, each a delta from the
        previous one of the same edge (the first from 0).
    then, optionally (older tiles end here), the start points in the tile: u32 count, and per
    start i32 lat and i32 lon in microdegrees, u8 kind (0 free car park, 1 station), u16 name
    length and the UTF-8 name.
"""
import gzip
import json
import math
import struct
import time
from pathlib import Path

import numpy as np

from . import surface

from .graph import classify
from .osm import WALK_HIGHWAYS

TILE_DLAT = 0.05
TILE_DLON = 0.08
PROFILE_STEP = 10.0      # metres between stored elevation values
FORMAT = "HHT1"
WALK = set(WALK_HIGHWAYS.split("|"))
EARTH_R = 6371000.0


def tile_of(lat, lon):
    return int(math.floor(lat / TILE_DLAT)), int(math.floor(lon / TILE_DLON))


def varint(v):
    """Zigzag + LEB128 for an int64 array, vectorised."""
    v = np.asarray(v, dtype=np.int64)
    u = ((v << 1) ^ (v >> 63)).astype(np.uint64)
    nb = np.ones(len(u), dtype=np.int64)
    for k in range(1, 10):
        nb += u >= np.uint64(1 << (7 * k)) if k < 9 else u >= np.uint64(1 << 63)
    pos = np.concatenate([[0], np.cumsum(nb)[:-1]])
    out = np.zeros(int(nb.sum()), dtype=np.uint8)
    for k in range(int(nb.max()) if len(nb) else 0):
        m = nb > k
        byte = (u[m] >> np.uint64(7 * k)) & np.uint64(0x7F)
        byte |= np.where(nb[m] > k + 1, 0x80, 0).astype(np.uint64)
        out[pos[m] + k] = byte.astype(np.uint8)
    return out.tobytes()


def read_ways(files, region, weights, starts=None):
    """Walkable ways that touch the region: {id: (node ids, lat, lon, paved, surface class)}.
    Free car parks and railway stations in it go into `starts` ({osm ref: start dict}); car
    parks in a motorway rest area, or reached only from a motorway, are left out (caraccess)."""
    import osmium
    from .caraccess import CarAccess
    from .pbf import _is_free_parking, _is_train_station, _start
    s, w, n, e = region
    out = {}
    pad = 0.03   # about 3 km: the roads around a car park near the region's edge
    car = CarAccess([(s - pad, w - pad, n + pad, e + pad)]) if starts is not None else None
    inside = lambda la, lo: s <= la <= n and w <= lo <= e
    for path in files:
        fp = (osmium.FileProcessor(str(path)).with_locations()
              .with_filter(osmium.filter.KeyFilter("highway", "amenity", "railway")))
        for o in fp:
            tags = dict(o.tags)
            if car is not None and "highway" in tags:
                if o.is_node():
                    car.add_node(tags, o.location.lat, o.location.lon)
                elif o.is_way():
                    car.add_way(tags, [(nd.ref, nd.lat, nd.lon) for nd in o.nodes if nd.location.valid()])
            if starts is not None and (_is_train_station(tags) or _is_free_parking(tags)):
                if o.is_node() and inside(o.location.lat, o.location.lon):
                    starts[f"node/{o.id}"] = _start(tags, o.location.lat, o.location.lon, f"node/{o.id}")
                elif o.is_way() and "highway" not in tags:
                    pts = [(nd.lat, nd.lon) for nd in o.nodes if nd.location.valid()]
                    if pts:
                        la = sum(p[0] for p in pts) / len(pts)
                        lo = sum(p[1] for p in pts) / len(pts)
                        if inside(la, lo):
                            starts[f"way/{o.id}"] = _start(tags, la, lo, f"way/{o.id}")
            if not o.is_way() or o.id in out:
                continue
            if tags.get("highway") not in WALK:
                continue
            c = classify(tags, weights)
            if c is None:
                continue
            pts = [(nd.ref, nd.lat, nd.lon) for nd in o.nodes if nd.location.valid()]
            if len(pts) < 2:
                continue
            a = np.array(pts)
            lat, lon = a[:, 1], a[:, 2]
            if not ((lat >= s) & (lat <= n) & (lon >= w) & (lon <= e)).any():
                continue
            paved, sf = c
            hw = tags.get("highway")
            sclass = 3 if hw in ("tertiary", "tertiary_link") else 1 if hw == "steps" else 2 if paved else 0
            kd, src = surface.kind(tags, weights)
            sclass |= (STRIP[kd] | (4 if src == "guess" else 0) | 8) << 2
            out[o.id] = (a[:, 0].astype(np.int64), lat, lon, bool(paved), sclass)
    if car is not None and starts:
        kept, dropped = car.filter(list(starts.values()))
        for d in dropped:
            del starts[d["osm"]]
        if dropped:
            print(f"  {len(dropped)} car parks left out: motorway rest areas or reached only from a motorway")
    return out

STRIP = {"earth": 0, "gravel": 1, "paved": 2}   # the strip class in bits 3-4


def split_edges(ways):
    """Path pieces between junctions, as graph.Net.build makes them."""
    ids = np.concatenate([w[0] for w in ways.values()] +
                         [np.array([w[0][0], w[0][-1]]) for w in ways.values()])
    uniq, cnt = np.unique(ids, return_counts=True)
    junction = set(uniq[cnt > 1].tolist())
    for nodes, lat, lon, paved, sclass in ways.values():
        start = 0
        last = len(nodes) - 1
        for i in range(1, len(nodes)):
            if i == last or int(nodes[i]) in junction:
                yield nodes[start], nodes[i], lat[start:i + 1], lon[start:i + 1], paved, sclass
                start = i


def _local(lat, lon, lat0, lon0):
    ky = math.pi * EARTH_R / 180.0
    return (lon - lon0) * ky * math.cos(math.radians(lat0)), (lat - lat0) * ky


def profile_points(lat, lon):
    """Evenly spaced points about PROFILE_STEP apart along a line, ends included."""
    x, y = _local(lat, lon, lat[0], lon[0])
    seg = np.hypot(np.diff(x), np.diff(y))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    n = max(1, int(math.ceil(cum[-1] / PROFILE_STEP)))
    t = np.linspace(0.0, cum[-1], n + 1)
    return np.interp(t, cum, lat), np.interp(t, cum, lon)


def encode_tile(i, j, edges, ele, scen, starts=()):
    """edges: list of (key a, key b, lat, lon, paved, sclass); ele: per edge profile (m)."""
    keys = sorted({int(k) for e in edges for k in (e[0], e[1])})
    idx = {k: n for n, k in enumerate(keys)}
    pos = {}
    for e in edges:
        pos[int(e[0])] = (e[2][0], e[3][0])
        pos[int(e[1])] = (e[2][-1], e[3][-1])
    nlat = np.array([round(pos[k][0] * 1e6) for k in keys], dtype=np.int64)
    nlon = np.array([round(pos[k][1] * 1e6) for k in keys], dtype=np.int64)
    karr = np.array(keys, dtype=np.int64)
    a = np.array([idx[int(e[0])] for e in edges], dtype=np.int64)
    b = np.array([idx[int(e[1])] for e in edges], dtype=np.int64)
    flags = np.array([(1 if e[4] else 0) | (e[5] << 1) for e in edges], dtype=np.uint8)  # e[5] holds bits 1-6
    sc = np.clip(np.round(np.asarray(scen) * 255), 0, 255).astype(np.uint8)
    inner = np.array([len(e[2]) - 2 for e in edges], dtype=np.int64)
    vd = []
    for e in edges:
        la = np.round(e[2][:-1] * 1e6).astype(np.int64)
        lo = np.round(e[3][:-1] * 1e6).astype(np.int64)
        if len(la) > 1:
            vd.append(np.column_stack([np.diff(la), np.diff(lo)]).ravel())
    vd = np.concatenate(vd) if vd else np.zeros(0, np.int64)
    ecount = np.array([len(z) for z in ele], dtype=np.int64)
    ed = np.concatenate([np.diff(np.round(np.asarray(z) * 10).astype(np.int64), prepend=0) for z in ele])
    streams = [
        varint(np.diff(karr, prepend=0)),
        varint(np.diff(nlat, prepend=0)),
        varint(np.diff(nlon, prepend=0)),
        varint(np.column_stack([a, b - a]).ravel()),
        flags.tobytes(),
        sc.tobytes(),
        varint(inner),
        varint(vd),
        varint(np.concatenate([ecount, ed])),
    ]
    out = bytearray(FORMAT.encode())
    out += struct.pack("<iiII", i, j, len(keys), len(edges))
    for s in streams:
        out += struct.pack("<I", len(s)) + s
    out += struct.pack("<I", len(starts))
    for st in starts:
        name = st["name"].encode()[:200]
        out += struct.pack("<iiBH", round(st["lat"] * 1e6), round(st["lon"] * 1e6),
                           1 if st["kind"] == "station" else 0, len(name)) + name
    return gzip.compress(bytes(out), 9, mtime=0)   # same input, same bytes


def offered_tiles(by_tile, ring=1, share=0.05):
    """The tiles the phone may search from: every tile within `ring` tiles (about 5.5 km)
    has at least `share` of the median path length. Where a neighbouring province's extract
    is missing, or the region ends, its tiles are (nearly) empty, so loops near that edge
    would run into a cut-off network and are not offered. Farmland tiles hold a tenth to a
    third of the median (Gelderland, 23 Dec), so the bar is set well below that."""
    km = {ti: sum(float(np.sum(np.hypot(np.diff(ed[2]) * 111.2,
                                         np.diff(ed[3]) * 111.2 * np.cos(np.radians(ed[2][0])))))
                  for ed in edges) for ti, edges in by_tile.items()}
    if not km:
        return []
    full = share * float(np.median(list(km.values())))
    return [[i, j] for (i, j) in sorted(km)
            if all(km.get((i + di, j + dj), 0.0) >= full
                   for di in range(-ring, ring + 1) for dj in range(-ring, ring + 1))]


def build(cfg, cache_dir, out, files=None):
    """Write <out>/<i>_<j>.bin.gz for the region in cfg['tiles'], plus index.json. The map
    extracts are tiles.extracts (downloaded once into cache_dir/pbf) unless files are given."""
    from . import pbf, scenery
    from .dem import DEM, make_raster
    t = cfg["tiles"]
    region = t["region"]
    if files is None:
        files = [pbf.download(r, cache_dir) for r in t["extracts"]]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print(f"Reading paths from {len(files)} extracts...")
    found = {}
    ways = read_ways(files, region, cfg["surface_weights"], found)
    starts_by_tile = {}
    for st in sorted(found.values(), key=lambda x: x["osm"]):
        starts_by_tile.setdefault(tile_of(st["lat"], st["lon"]), []).append(st)
    print(f"  {len(ways)} ways, {len(found)} car parks and stations in {time.time() - t0:.0f}s")
    by_tile = {}
    s, w, n, e = region
    for ed in split_edges(ways):
        m = len(ed[2]) // 2
        ti = tile_of(ed[2][m], ed[3][m])
        lat, lon = ti[0] * TILE_DLAT, ti[1] * TILE_DLON
        if s <= lat + TILE_DLAT / 2 <= n and w <= lon + TILE_DLON / 2 <= e:
            by_tile.setdefault(ti, []).append(ed)
    del ways
    print(f"  {sum(map(len, by_tile.values()))} edges in {len(by_tile)} tiles")
    skey = "tiles-" + "_".join(f"{v:g}" for v in region)
    if not (Path(cache_dir) / f"scenic_{skey}.json").exists():
        print("Reading scenery...")
        scenery.extract(files, {skey: (s, w, n, e)}, cache_dir)
    polys = scenery.load_polygons(Path(cache_dir) / f"scenic_{skey}.json")
    import shapely
    from shapely.strtree import STRtree
    tree = STRtree(polys) if polys else None   # one index for the region, not one per tile
    dem = DEM([make_raster(p, cache_dir, res=cfg.get("dem_resolution_m", 5)) for p in t["dem"]])
    index = []
    total = 0
    import hashlib
    digest = hashlib.sha1()
    for k, (ti, edges) in enumerate(sorted(by_tile.items())):
        bb = (ti[0] * TILE_DLAT - 0.01, ti[1] * TILE_DLON - 0.015,
              (ti[0] + 1) * TILE_DLAT + 0.01, (ti[1] + 1) * TILE_DLON + 0.015)
        dem.ensure_bbox(bb)
        pts = [profile_points(ed[2], ed[3]) for ed in edges]
        lat = np.concatenate([p[0] for p in pts])
        lon = np.concatenate([p[1] for p in pts])
        z = np.asarray(dem.sample(lat, lon), dtype=float)
        bad = np.isnan(z)
        if bad.all():
            z[:] = 0.0
        elif bad.any():
            ii = np.arange(len(z))
            z[bad] = np.interp(ii[bad], ii[~bad], z[~bad])
        inside = np.zeros(len(lat))
        if tree is not None:
            hit, _ = tree.query(shapely.points(lon, lat), predicate="within")
            inside[hit] = 1.0
        ele, scen, p0 = [], [], 0
        for p in pts:
            c = len(p[0])
            ele.append(z[p0:p0 + c])
            scen.append(inside[p0:p0 + c].mean())
            p0 += c
        data = encode_tile(ti[0], ti[1], edges, ele, scen, starts_by_tile.get(ti, ()))
        (out / f"{ti[0]}_{ti[1]}.bin.gz").write_bytes(data)
        digest.update(data)
        total += len(data)
        index.append([ti[0], ti[1], len(data)])
        if k % 50 == 0:
            print(f"  tile {k + 1}/{len(by_tile)}, {total / 1e6:.1f} MB, {time.time() - t0:.0f}s", flush=True)
    offer = offered_tiles(by_tile)
    print(f"  loops offered from {len(offer)} of {len(by_tile)} tiles")
    meta = {"format": FORMAT, "name": t.get("name", ""), "tile_dlat": TILE_DLAT, "tile_dlon": TILE_DLON,
            "region": region, "dem": t["dem"], "built": time.strftime("%Y-%m-%d"),
            # names this data in a loop's recipe: a rebuild with other data gets another one
            "version": digest.hexdigest()[:8],
            "tiles": index, "offer": offer}
    (out / "index.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(f"Wrote {len(index)} tiles, {total / 1e6:.1f} MB, in {time.time() - t0:.0f}s")
