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
        2 paved, 3 busy road)
     6. per edge: one byte, share of the edge in woods, heath, water or reserves, 0-255
     7. per edge: number of inner vertices
     8. inner vertices: lat, lon in microdegrees, deltas from the previous
        point, starting at node a (node b closes the line)
     9. per edge: number of elevation values (evenly spaced from a to b, about 10 m
        apart); then, edge after edge, the values in decimetres, each a delta from the
        previous one of the same edge (the first from 0).
"""
import gzip
import json
import math
import struct
import time
from pathlib import Path

import numpy as np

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


def read_ways(files, region, weights):
    """Walkable ways that touch the region: {id: (node ids, lat, lon, paved, surface class)}."""
    import osmium
    s, w, n, e = region
    out = {}
    for path in files:
        fp = (osmium.FileProcessor(str(path)).with_locations()
              .with_filter(osmium.filter.KeyFilter("highway")))
        for o in fp:
            if not o.is_way() or o.id in out:
                continue
            tags = dict(o.tags)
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
            out[o.id] = (a[:, 0].astype(np.int64), lat, lon, bool(paved), sclass)
    return out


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


def encode_tile(i, j, edges, ele, scen):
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
    flags = np.array([(1 if e[4] else 0) | (e[5] << 1) for e in edges], dtype=np.uint8)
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
    return gzip.compress(bytes(out), 9, mtime=0)   # same input, same bytes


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
    ways = read_ways(files, region, cfg["surface_weights"])
    print(f"  {len(ways)} ways in {time.time() - t0:.0f}s")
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
        data = encode_tile(ti[0], ti[1], edges, ele, scen)
        (out / f"{ti[0]}_{ti[1]}.bin.gz").write_bytes(data)
        digest.update(data)
        total += len(data)
        index.append([ti[0], ti[1], len(data)])
        if k % 50 == 0:
            print(f"  tile {k + 1}/{len(by_tile)}, {total / 1e6:.1f} MB, {time.time() - t0:.0f}s", flush=True)
    meta = {"format": FORMAT, "name": t.get("name", ""), "tile_dlat": TILE_DLAT, "tile_dlon": TILE_DLON,
            "region": region, "dem": t["dem"], "built": time.strftime("%Y-%m-%d"),
            # names this data in a loop's recipe: a rebuild with other data gets another one
            "version": digest.hexdigest()[:8],
            "tiles": index}
    (out / "index.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(f"Wrote {len(index)} tiles, {total / 1e6:.1f} MB, in {time.time() - t0:.0f}s")
