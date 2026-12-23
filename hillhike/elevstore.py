"""Our own elevation store: the best bare-earth heights per region, fetched once from the
national services and kept as one PMTiles archive per region.

Why: city builds and the phone network tiles both need elevation, and asking the national
services every time is slow, rate-limited and unreachable from some sandboxes. The store is
filled once per region in CI, then read by range requests (or from a local copy).

Layout (docs/elevation-store.md):
    Web Mercator XYZ tiles at zoom 15, 256 px (about 3 m at 52° N, 4.8 m at the equator),
    heights in the Mapbox terrain-RGB encoding (0.1 m steps, h = -10000 + v / 10), lossless
    PNG or WebP. No data is v = 0. One archive per region, regions in elevation/regions.yaml.
    The same tiles can be drawn by MapLibre as a raster-dem source (hillshade, 3D terrain).

    python -m hillhike.elevstore build gelderland            # writes elevation-gelderland.pmtiles
    python -m hillhike.elevstore info elevation-gelderland.pmtiles
"""
import argparse
import io
import json
import math
import multiprocessing as mp
import os
import time
from pathlib import Path

import numpy as np
import requests
import yaml
from PIL import Image

ZOOM = 15
PX = 256
NODATA_BELOW = -9000.0
REGIONS = Path(__file__).resolve().parent.parent / "elevation" / "regions.yaml"
REPO = "arwin4/hillhike"
RELEASE_URL = "https://github.com/" + REPO + "/releases/download/{tag}/elevation-{region}.pmtiles"


# ---- tile maths ---------------------------------------------------------------------
def lonlat_to_px(lon, lat, z=ZOOM):
    """Global pixel coordinates (continuous; pixel centres at .5) at zoom z."""
    n = PX * 2 ** z
    lon = np.asarray(lon, float)
    lat = np.radians(np.asarray(lat, float))
    return (lon + 180.0) / 360.0 * n, (1 - np.log(np.tan(lat) + 1 / np.cos(lat)) / math.pi) / 2 * n


def px_to_lonlat(gx, gy, z=ZOOM):
    n = PX * 2 ** z
    lon = np.asarray(gx, float) / n * 360.0 - 180.0
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.asarray(gy, float) / n))))
    return lon, lat


def tiles_in_bbox(bbox, z=ZOOM):
    s, w, n, e = bbox
    x0, y0 = lonlat_to_px(w, n, z)
    x1, y1 = lonlat_to_px(e, s, z)
    return [(int(x), int(y)) for y in range(int(y0 // PX), int(y1 // PX) + 1)
            for x in range(int(x0 // PX), int(x1 // PX) + 1)]


# ---- encoding -----------------------------------------------------------------------
def encode(h, fmt="png"):
    v = np.where(np.isfinite(h), np.round((h + 10000.0) * 10.0), 0).astype(np.uint32)
    rgb = np.stack([(v >> 16) & 255, (v >> 8) & 255, v & 255], axis=-1).astype(np.uint8)
    buf = io.BytesIO()
    if fmt == "webp":
        Image.fromarray(rgb).save(buf, "WEBP", lossless=True, quality=100, method=4)
    else:
        # level 6: ten times faster than 9 for about 10% larger tiles
        Image.fromarray(rgb).save(buf, "PNG", compress_level=6)
    return buf.getvalue()


def decode(data):
    rgb = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(np.int64)
    h = (-10000.0 + (rgb[..., 0] * 65536 + rgb[..., 1] * 256 + rgb[..., 2]) / 10.0)
    h = h.astype(np.float32)
    h[h < NODATA_BELOW] = np.nan
    return h


# ---- building -----------------------------------------------------------------------
def load_regions(path=REGIONS):
    return yaml.safe_load(Path(path).read_text())


def _sources(region, cache_dir):
    from .dem import make_raster
    out = []
    for s in region["sources"]:
        r = make_raster(s["name"], cache_dir, res=float(s.get("res", 5.0)))
        out.append((r, s.get("bbox", region["bbox"])))
    return out


def build(name, out_path=None, cache_dir="cache_elev", fmt="png", regions=None):
    """Fill one region: every zoom-15 tile in its bbox, each pixel from the first source
    that has data there (national laser data first, the worldwide model last)."""
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer

    region = (regions or load_regions())[name]
    out_path = Path(out_path or f"elevation-{name}.pmtiles")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    srcs = _sources(region, cache_dir)
    t0 = time.time()
    for r, bb in srcs:
        print(f"[{r.name}] fetching {bb}")
        try:
            from .dem import Terrain50Raster, WCSRaster
            if isinstance(r, WCSRaster) and not isinstance(r, Terrain50Raster):
                # web services: several requests at once
                r.ensure_bbox(tuple(bb), workers=int(region.get("workers", 4)))
            else:
                r.ensure_bbox(tuple(bb))
        except RuntimeError as e:
            # a rate-limited service must not sink the region: the next source fills in,
            # and the shares printed at the end show how much it had to
            print(f"[{r.name}] unavailable, using the next source: {e}")
            r.failed = True
    t_fetch = time.time() - t0

    tiles = sorted(tiles_in_bbox(region["bbox"]), key=lambda t: zxy_to_tileid(ZOOM, *t))
    used = {r.name: 0 for r, _ in srcs}
    written = nbytes = 0
    t1 = time.time()
    # Encoding is CPU-bound: worker processes forked after the fetch share the sources'
    # arrays copy-on-write. Chunks come back in order, so the archive stays clustered.
    global _BUILD
    _BUILD = (srcs, fmt)
    chunks = [tiles[i:i + 200] for i in range(0, len(tiles), 200)]
    nproc = int(region.get("processes", os.cpu_count() or 1))
    with open(out_path, "wb") as f:
        w = Writer(f)
        pool = mp.get_context("fork").Pool(nproc) if nproc > 1 else None
        results = pool.imap(_encode_chunk, chunks) if pool else map(_encode_chunk, chunks)
        for k, (done, counts) in enumerate(results):
            for tid, data in done:
                w.write_tile(tid, data)
                written += 1
                nbytes += len(data)
            for name_, c in counts.items():
                used[name_] += c
            if k % 10 == 0:
                print(f"  tiles {(k + 1) * 200}/{len(tiles)}", flush=True)
        if pool:
            pool.close()
        s, wst, n, e = region["bbox"]
        meta = {"name": f"elevation-{name}", "encoding": "mapbox", "format": fmt,
                "sources": [r.name for r, _ in srcs],
                "credits": region.get("credits", ""), "built": time.strftime("%Y-%m-%d")}
        w.finalize({
            "tile_type": TileType.WEBP if fmt == "webp" else TileType.PNG,
            "tile_compression": Compression.NONE,
            "min_lon_e7": int(wst * 1e7), "min_lat_e7": int(s * 1e7),
            "max_lon_e7": int(e * 1e7), "max_lat_e7": int(n * 1e7),
            "center_zoom": ZOOM, "center_lon_e7": int((wst + e) / 2 * 1e7),
            "center_lat_e7": int((s + n) / 2 * 1e7)}, meta)
    # tiles read back from an earlier build of the store would be stale now
    import shutil
    shutil.rmtree(cache_dir / "dem_store", ignore_errors=True)
    total = sum(used.values()) or 1
    stats = {"region": name, "tiles": written, "mb": round(out_path.stat().st_size / 2**20, 1),
             "km2": round(_bbox_km2(region["bbox"])), "fetch_min": round(t_fetch / 60, 1),
             "encode_min": round((time.time() - t1) / 60, 1),
             "share": {k: round(v / total, 3) for k, v in used.items()}}
    stats["kb_per_km2"] = round(stats["mb"] * 1024 / max(stats["km2"], 1), 1)
    print(json.dumps(stats))
    return stats


_BUILD = None


def _encode_chunk(chunk):
    """Heights for a run of tiles from the build's sources, encoded; empty tiles skipped."""
    from pmtiles.tile import zxy_to_tileid
    srcs, fmt = _BUILD
    out, used = [], {}
    for tx, ty in chunk:
        gx, gy = np.meshgrid(tx * PX + np.arange(PX) + 0.5, ty * PX + np.arange(PX) + 0.5)
        lon, lat = px_to_lonlat(gx.ravel(), gy.ravel())
        h = np.full(lon.shape, np.nan)
        for r, bb in srcs:
            s, w, n, e = bb
            need = np.isnan(h) & (lat >= s) & (lat <= n) & (lon >= w) & (lon <= e)
            if not need.any():
                continue
            v = r.sample(lat[need], lon[need])
            h[need] = v
            used[r.name] = used.get(r.name, 0) + int(np.isfinite(v).sum())
        if np.isnan(h).all():
            continue                                    # sea or outside every source
        out.append((zxy_to_tileid(ZOOM, tx, ty), encode(h.reshape(PX, PX), fmt)))
    return out, used


def _bbox_km2(bbox):
    s, w, n, e = bbox
    return (n - s) * 111.2 * (e - w) * 111.2 * math.cos(math.radians((s + n) / 2))


# ---- reading ------------------------------------------------------------------------
def _release_asset(tag, region):
    """URL and headers for a release asset. The repository is private, so with a token
    (GITHUB_TOKEN in Actions, GH_TOKEN elsewhere) assets go through the API, which redirects
    to a signed URL that honours range requests; without one, the public download URL."""
    import os
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return RELEASE_URL.format(tag=tag, region=region), {}
    auth = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    r = requests.get(f"https://api.github.com/repos/{REPO}/releases/tags/{tag}",
                     headers=auth, timeout=60)
    r.raise_for_status()
    name = f"elevation-{region}.pmtiles"
    asset = next(a for a in r.json()["assets"] if a["name"] == name)
    return asset["url"], {"Authorization": f"Bearer {token}", "Accept": "application/octet-stream"}


def _range_source(url, headers=None):
    """PMTiles byte source over HTTP range requests, with the directories cached."""
    sess = requests.Session()
    memo = {}
    headers = headers or {}

    def get_bytes(offset, length):
        key = (offset, length)
        if key in memo:
            return memo[key]
        for attempt in range(5):
            try:
                r = sess.get(url, headers={**headers,
                                           "Range": f"bytes={offset}-{offset + length - 1}"},
                             timeout=60)
                if r.status_code in (200, 206):
                    data = r.content if r.status_code == 206 else r.content[offset:offset + length]
                    if length <= 1 << 16:          # header and directories, not tiles
                        memo[key] = data
                    return data
            except requests.RequestException:
                pass
            time.sleep(2 ** attempt)
        raise RuntimeError(f"elevation store unreachable: {url}")

    return get_bytes


class StoreRaster:
    """Reads heights from store archives, as a `dem:` provider named `store` (every region
    in elevation/regions.yaml) or `store:<region>`. Local copies in <cache>/elevation/ are
    used when present; otherwise tiles come by range requests from the GitHub release."""

    failed = False

    def __init__(self, cache_dir, only=None):
        from pmtiles.reader import MmapSource, Reader
        self.name = f"store:{only}" if only else "store"
        self.tiles = {}
        self.readers = []
        regions = load_regions()
        local_dir = Path(cache_dir) / "elevation"
        self.tile_dir = Path(cache_dir) / "dem_store"
        self.tile_dir.mkdir(parents=True, exist_ok=True)
        for name, reg in regions.items():
            if only and name != only:
                continue
            local = local_dir / f"elevation-{name}.pmtiles"
            if local.exists():
                src = MmapSource(open(local, "rb"))
            elif reg.get("release"):
                src = _range_source(*_release_asset(reg["release"], name))
            else:
                continue
            self.readers.append((name, reg["bbox"], Reader(src)))

    def ensure_bbox(self, bbox, budget=None):
        pass                                # tiles are read lazily and cached per tile

    def _tile(self, tx, ty):
        key = (tx, ty)
        if key in self.tiles:
            return self.tiles[key]
        path = self.tile_dir / f"{tx}_{ty}.npy"
        a = None
        if path.exists():
            a = np.load(path)
        else:
            w0, n0 = px_to_lonlat(tx * PX, ty * PX)
            e0, s0 = px_to_lonlat((tx + 1) * PX, (ty + 1) * PX)
            for name, (s, w, n, e), rd in self.readers:
                if s0 <= n and n0 >= s and w0 <= e and e0 >= w:   # tile overlaps the region
                    data = rd.get(ZOOM, tx, ty)
                    if data:
                        a = decode(data)
                        break
            if a is None:
                a = np.full((PX, PX), np.nan, np.float32)
            np.save(path, a)
        self.tiles[key] = a
        return a

    def sample(self, lat, lon):
        """Bilinear between pixel centres, across tile edges."""
        gx, gy = lonlat_to_px(np.atleast_1d(lon), np.atleast_1d(lat))
        fx, fy = gx - 0.5, gy - 0.5
        x0, y0 = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
        dx, dy = fx - x0, fy - y0
        out = np.zeros(gx.shape)
        for ox, oy, wgt in ((0, 0, (1 - dx) * (1 - dy)), (1, 0, dx * (1 - dy)),
                            (0, 1, (1 - dx) * dy), (1, 1, dx * dy)):
            px, py = x0 + ox, y0 + oy
            tx, ty = px // PX, py // PX
            v = np.empty(gx.shape)
            for t in set(zip(tx.tolist(), ty.tolist())):
                m = (tx == t[0]) & (ty == t[1])
                v[m] = self._tile(*t)[py[m] - t[1] * PX, px[m] - t[0] * PX]
            out += wgt * v
        return out


def info(path):
    from pmtiles.reader import MmapSource, Reader, all_tiles
    with open(path, "rb") as f:
        src = MmapSource(f)
        rd = Reader(src)
        h, meta = rd.header(), rd.metadata()
        n = sum(1 for _ in all_tiles(src))
    print(json.dumps({"tiles": n, "type": str(h["tile_type"]), "meta": meta}, indent=1))


def main():
    ap = argparse.ArgumentParser(prog="hillhike.elevstore")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("region")
    b.add_argument("--out")
    b.add_argument("--cache", default="cache_elev")
    b.add_argument("--format", default="png", choices=["png", "webp"])
    i = sub.add_parser("info")
    i.add_argument("path")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.region, a.out, a.cache, a.format)
    else:
        info(a.path)


if __name__ == "__main__":
    main()


# ---- Mapterhorn ---------------------------------------------------------------------
MAPTERHORN = "https://s3.us-west-2.amazonaws.com/us-west-2.opendata.source.coop/mapterhorn/mapterhorn/"


class MapterhornRaster:
    """Mapterhorn terrain tiles (mapterhorn.com) as a `dem:` provider named `mapterhorn`:
    open national laser data blended with Copernicus GLO-30 where there is none, terrarium
    encoding, 512 px. Zoom 13+ lives in one archive per zoom-6 square, read by range requests
    from the source.coop mirror (reachable from the sandbox). Each spot uses the highest
    zoom that has a tile there, so laser data (z15–17) where it exists, GLO-30 (z12–14)
    elsewhere; `mapterhorn:<z>` caps the zoom. Check a country against laser data before
    scoring loops on it: in the Veluwe it is GLO-30 (docs/elevation-store.md)."""

    failed = False
    px = 512

    def __init__(self, cache_dir, max_zoom=17):
        self.name = "mapterhorn"
        self.max_zoom = max_zoom
        self.dir = Path(cache_dir) / "dem_mapterhorn"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.readers, self.tiles = {}, {}

    def ensure_bbox(self, bbox, budget=None):
        pass                                # tiles are read lazily and cached per tile

    def _reader(self, name):
        from pmtiles.reader import Reader
        if name not in self.readers:
            self.readers[name] = Reader(_range_source(MAPTERHORN + name))
        return self.readers[name]

    def _get(self, z, x, y):
        """Decoded tile or None; z >= 13 from the zoom-6 square's archive, else planet."""
        key = (z, x, y)
        if key in self.tiles:
            return self.tiles[key]
        path = self.dir / f"{z}_{x}_{y}.npy"
        if path.exists():
            a = np.load(path)
        else:
            name = f"6-{x >> (z - 6)}-{y >> (z - 6)}.pmtiles" if z >= 13 else "planet.pmtiles"
            try:
                data = self._reader(name).get(z, x, y)
            except RuntimeError:
                data = None
            if data is None:
                a = np.zeros((0, 0), np.float32)            # remembered as missing
            else:
                rgb = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(np.float32)
                a = rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768
            np.save(path, a)
        a = a if a.size else None
        self.tiles[key] = a
        return a

    def sample(self, lat, lon):
        lat, lon = np.atleast_1d(lat).astype(float), np.atleast_1d(lon).astype(float)
        out = np.full(lat.shape, np.nan)
        if not len(lat):
            return out
        # highest zoom first; points without a tile there drop to the next zoom down
        for z in range(self.max_zoom, 11, -1):
            m = np.isnan(out)
            if not m.any():
                break
            gx, gy = lonlat_to_px(lon[m], lat[m], z)
            gx, gy = gx * 2 - 0.5, gy * 2 - 0.5     # 512 px tiles: twice the 256 px counts
            x0, y0 = np.floor(gx).astype(np.int64), np.floor(gy).astype(np.int64)
            dx, dy = gx - x0, gy - y0
            acc = np.zeros(m.sum())
            for ox, oy, w in ((0, 0, (1 - dx) * (1 - dy)), (1, 0, dx * (1 - dy)),
                              (0, 1, (1 - dx) * dy), (1, 1, dx * dy)):
                px, py = x0 + ox, y0 + oy
                tx, ty = px // self.px, py // self.px
                v = np.full(m.sum(), np.nan)
                for t in set(zip(tx.tolist(), ty.tolist())):
                    a = self._get(z, *t)
                    if a is not None:
                        k = (tx == t[0]) & (ty == t[1])
                        v[k] = a[py[k] - t[1] * self.px, px[k] - t[0] * self.px]
                acc += w * v
            out[m] = acc
        return out
