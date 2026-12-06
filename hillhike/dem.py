"""Elevation: WCS services (AHN for the Netherlands, DGM for North Rhine-Westphalia,
the Environment Agency's LIDAR composite for England) and OS Terrain 50 for Great Britain.

WCS tiles are requested on a fixed grid in the service's own CRS, downsampled
server-side where the service supports it, and cached as .npy files.
"""
import io
import zipfile
import logging
import math
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import requests
import tifffile
from pyproj import Transformer

from .osm import USER_AGENT

PROVIDERS = {
    "ahn": {
        "url": "https://service.pdok.nl/rws/ahn/wcs/v1_0",
        "epsg": 28992,
        "coverage_hint": "dtm_05m",
        "native_res": 0.5,
    },
    "nrw": {
        "url": "https://www.wcs.nrw.de/geobasis/wcs_nw_dgm",
        "epsg": 25832,
        "coverage_hint": "dgm",
        "native_res": 1.0,
    },
    # England: EA LIDAR composite DTM (bare earth, open licence). The 2 m composite is
    # used rather than the 1 m one because 5 m samples are enough (docs/design.md) and
    # it halves the work if the server refuses to downsample.
    "ea": {
        "url": "https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-2m/wcs",
        "epsg": 27700,
        "coverage_hint": "dtm",
        "native_res": 2.0,
    },
    "ea1m": {
        "url": "https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-1m/wcs",
        "epsg": 27700,
        "coverage_hint": "dtm",
        "native_res": 1.0,
    },
}

# Credits shown on the overview page, per provider.
CREDITS = {
    "ahn": "AHN", "nrw": "Geobasis NRW",
    "ea": "Environment Agency LIDAR (OGL)", "ea1m": "Environment Agency LIDAR (OGL)",
    "os50": "OS Terrain 50 © Crown copyright",
}


# Sources that gave up during this process (rate limits). Rasters are made per hotspot,
# so this is what stops every hotspot from waiting out the same retries again.
UNAVAILABLE = set()


def make_raster(name, cache_dir, res=5.0):
    """The raster for one provider name as used in config.yaml (`dem:` lists)."""
    if name == "os50":
        r = Terrain50Raster(cache_dir)
    elif name == "cop30":
        r = CopernicusRaster(cache_dir)
    elif name == "wal":
        r = ArcGISRaster(cache_dir)
    else:
        r = WCSRaster(name, cache_dir, res=res)
    r.failed = name in UNAVAILABLE
    return r

logging.getLogger("tifffile").setLevel(logging.ERROR)

AXIS_LABEL_PAIRS = [("x", "y"), ("X", "Y"), ("E", "N"), ("Long", "Lat")]


class WCSRaster:
    pause_s = 1.0       # seconds between requests to the same service
    failed = False      # set by DEM when the service stays unavailable for this run

    def __init__(self, name, cache_dir, res=5.0, tile_m=2000.0):
        p = PROVIDERS[name]
        self.name = name
        self.url = p["url"]
        self.epsg = p["epsg"]
        self.hint = p["coverage_hint"]
        self.native_res = p["native_res"]
        self.res = res
        self.tile_m = tile_m
        self.n = int(round(tile_m / res))
        self.dir = Path(cache_dir) / f"dem_{name}_{int(res * 10)}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.to_crs = Transformer.from_crs(4326, self.epsg, always_xy=True)
        self.coverage = None
        self.axes = None
        self.scaling_ok = True
        self.tiles = {}

    # ---- service discovery -------------------------------------------------
    def _get(self, params, timeout=120):
        # Rate limits (429) and server errors are retried with a long back-off. They must
        # not reach _read, which would read them as "no data here" and cache empty tiles.
        for attempt in range(6):
            try:
                r = requests.get(self.url, params=params, timeout=timeout,
                                 headers={"User-Agent": USER_AGENT})
                if r.status_code == 429 or r.status_code >= 500:
                    print(f"  [{self.name}] HTTP {r.status_code}, waiting before retry")
                    time.sleep(30 * (attempt + 1))
                    continue
                # A short pause between requests keeps a 169-tile area under the
                # services' rate limits (the EA service answered 429 after a burst).
                time.sleep(self.pause_s)
                return r
            except requests.RequestException:
                time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"{self.name}: service unreachable or rate-limited")

    def _discover(self):
        if self.coverage:
            return
        meta = self.dir / "coverage.txt"
        if meta.exists():
            parts = meta.read_text().split()
            self.coverage, self.axes = parts[0], (parts[1], parts[2])
            self.scaling_ok = parts[3] == "1" if len(parts) > 3 else True
            return
        r = self._get({"SERVICE": "WCS", "VERSION": "2.0.1", "REQUEST": "GetCapabilities"})
        ids = re.findall(r"<(?:\w+:)?CoverageId>([^<]+)</", r.text)
        if not ids:
            raise RuntimeError(f"{self.name}: no coverages in capabilities")
        match = [i for i in ids if self.hint.lower() in i.lower()]
        self.coverage = (match or ids)[0]
        r = self._get({"SERVICE": "WCS", "VERSION": "2.0.1", "REQUEST": "DescribeCoverage",
                       "COVERAGEID": self.coverage})
        m = re.search(r'axisLabels="([^"]+)"', r.text)
        if m:
            labels = m.group(1).split()
            self.axes = (labels[0], labels[1])
        else:
            self.axes = AXIS_LABEL_PAIRS[0]
        print(f"  [{self.name}] coverage {self.coverage}, axes {self.axes}")

    def _save_meta(self):
        (self.dir / "coverage.txt").write_text(
            f"{self.coverage} {self.axes[0]} {self.axes[1]} {int(self.scaling_ok)}")

    # ---- tiles ---------------------------------------------------------------
    def _tile_path(self, i, j):
        return self.dir / f"t_{i}_{j}.npy"

    def _fetch_tile(self, i, j):
        self._discover()
        x0, y0 = i * self.tile_m, j * self.tile_m
        x1, y1 = x0 + self.tile_m, y0 + self.tile_m
        ax, ay = self.axes
        base = [("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
                ("COVERAGEID", self.coverage), ("FORMAT", "image/tiff"),
                ("SUBSET", f"{ax}({x0},{x1})"), ("SUBSET", f"{ay}({y0},{y1})")]
        arr = None
        if self.scaling_ok:
            r = self._get(base + [("SCALESIZE", f"{ax}({self.n}),{ay}({self.n})")], timeout=180)
            arr = self._read(r)
            if arr is None:
                if "scal" in r.text[:3000].lower():
                    self.scaling_ok = False
                    print(f"  [{self.name}] server-side scaling refused, using native tiles")
                else:
                    # Outside the service's coverage (e.g. AHN over Germany).
                    self._save_meta()
                    return np.full((self.n, self.n), np.nan, np.float32)
        if arr is None:
            # Native resolution in sub-tiles, block-averaged locally.
            sub = 4
            step = self.tile_m / sub
            k = max(1, int(round(self.res / self.native_res)))
            blocks = []
            for sj in reversed(range(sub)):
                row = []
                for si in range(sub):
                    sx0, sy0 = x0 + si * step, y0 + sj * step
                    q = [p for p in base if p[0] != "SUBSET"] + [
                        ("SUBSET", f"{ax}({sx0},{sx0 + step})"),
                        ("SUBSET", f"{ay}({sy0},{sy0 + step})")]
                    a = self._read(self._get(q, timeout=300))
                    if a is None:
                        a = np.full((int(step / self.native_res),) * 2, np.nan, np.float32)
                    h, w = (a.shape[0] // k) * k, (a.shape[1] // k) * k
                    a = np.nanmean(a[:h, :w].reshape(h // k, k, w // k, k), axis=(1, 3))
                    row.append(a)
                blocks.append(np.hstack(row))
            arr = np.vstack(blocks)
        self._save_meta()
        return arr.astype(np.float32)

    @staticmethod
    def _read(r):
        ctype = r.headers.get("content-type", "")
        if r.status_code != 200 or "xml" in ctype or "html" in ctype:
            return None
        try:
            a = tifffile.imread(io.BytesIO(r.content)).astype(np.float32)
        except Exception:
            return None
        if a.ndim == 3:
            a = a[..., 0] if a.shape[-1] < a.shape[0] else a[0]
        a[(a > 5000) | (a < -500)] = np.nan
        return a

    def _tile(self, i, j):
        key = (i, j)
        if key not in self.tiles:
            p = self._tile_path(i, j)
            if p.exists():
                a = np.load(p)
            elif self.failed:
                # The service gave up earlier in this run: leave the tile empty, not cached.
                return np.full((self.n, self.n), np.nan, np.float32)
            else:
                a = self._fetch_tile(i, j)
                np.save(p, a)
            self.tiles[key] = a
        return self.tiles[key]

    def ensure_bbox(self, bbox, budget=None):
        """Download all tiles covering bbox (south, west, north, east)."""
        s, w, n, e = bbox
        xs, ys = self.to_crs.transform([w, e, w, e], [s, s, n, n])
        i0, i1 = int(math.floor(min(xs) / self.tile_m)), int(math.floor(max(xs) / self.tile_m))
        j0, j1 = int(math.floor(min(ys) / self.tile_m)), int(math.floor(max(ys) / self.tile_m))
        todo = [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)
                if not self._tile_path(i, j).exists()]
        for k, (i, j) in enumerate(todo):
            if budget:
                budget.need(15)
            print(f"  [{self.name}] tile {k + 1}/{len(todo)}", end="\r", flush=True)
            self._tile(i, j)
        if todo:
            print()

    def sample(self, lat, lon):
        """Bilinear sample; NaN where the tile has no data."""
        x, y = self.to_crs.transform(np.asarray(lon), np.asarray(lat))
        x = np.atleast_1d(x)
        y = np.atleast_1d(y)
        out = np.full(x.shape, np.nan)
        ti = np.floor(x / self.tile_m).astype(int)
        tj = np.floor(y / self.tile_m).astype(int)
        for i, j in set(zip(ti.tolist(), tj.tolist())):
            m = (ti == i) & (tj == j)
            a = self._tile(i, j)
            n = a.shape[0]
            res = self.tile_m / n
            # pixel centres; row 0 is the top (north) edge
            fx = (x[m] - i * self.tile_m) / res - 0.5
            fy = ((j + 1) * self.tile_m - y[m]) / res - 0.5
            c0 = np.clip(np.floor(fx).astype(int), 0, n - 2)
            r0 = np.clip(np.floor(fy).astype(int), 0, n - 2)
            dx = np.clip(fx - c0, 0, 1)
            dy = np.clip(fy - r0, 0, 1)
            v = (a[r0, c0] * (1 - dx) * (1 - dy) + a[r0, c0 + 1] * dx * (1 - dy)
                 + a[r0 + 1, c0] * (1 - dx) * dy + a[r0 + 1, c0 + 1] * dx * dy)
            out[m] = v
        return out


OS_DOWNLOADS = "https://api.os.uk/downloads/v1/products/Terrain50/downloads"


def os_tile_name(e, n):
    """OS National Grid 10 km square name, e.g. 'tq15', for easting/northing in metres."""
    e100, n100 = int(e // 100000), int(n // 100000)
    l1 = (19 - n100) - (19 - n100) % 5 + (e100 + 10) // 5
    l2 = (19 - n100) * 5 % 25 + e100 % 5
    l1 += l1 > 7     # the grid alphabet skips I
    l2 += l2 > 7
    return f"{chr(97 + l1)}{chr(97 + l2)}{int(e % 100000) // 10000}{int(n % 100000) // 10000}"


class Terrain50Raster(WCSRaster):
    """OS Terrain 50 (50 m, Great Britain, open data): the fallback where the laser
    composite has gaps. The whole of GB is one ~160 MB zip of nested per-10 km zips with
    ASCII grids, downloaded once; tiles are read from it on demand."""

    def __init__(self, cache_dir):
        self.name = "os50"
        self.epsg = 27700
        self.tile_m = 10000.0
        self.res = 50.0
        self.n = 200
        self.dir = Path(cache_dir) / "dem_os50"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.to_crs = Transformer.from_crs(4326, self.epsg, always_xy=True)
        self.tiles = {}
        self._zip = None
        self._index = None

    def _archive(self):
        if self._zip is not None:
            return self._zip
        path = self.dir / "terrain50_gb_asc.zip"
        if not path.exists():
            r = requests.get(OS_DOWNLOADS, timeout=60, headers={"User-Agent": USER_AGENT})
            r.raise_for_status()
            files = [f for f in r.json() if f.get("area") == "GB" and "ASCII" in f.get("format", "")]
            if not files:
                raise RuntimeError("os50: no ASCII grid download listed by the OS Downloads API")
            print(f"  [os50] downloading OS Terrain 50 ({files[0].get('size', 0) // 2**20} MB, once)")
            tmp = path.with_suffix(".part")
            with requests.get(files[0]["url"], stream=True, timeout=120,
                              headers={"User-Agent": USER_AGENT}) as d:
                d.raise_for_status()
                with open(tmp, "wb") as f:
                    for chunk in d.iter_content(1 << 20):
                        f.write(chunk)
            tmp.rename(path)
        self._zip = zipfile.ZipFile(path)
        self._index = {}
        for nm in self._zip.namelist():
            base = nm.rsplit("/", 1)[-1].lower()
            if base.endswith(".zip"):
                self._index[base.split("_")[0]] = nm
        return self._zip

    def _fetch_tile(self, i, j):
        nan = np.full((self.n, self.n), np.nan, np.float32)
        z = self._archive()
        inner = self._index.get(os_tile_name(i * self.tile_m + 1, j * self.tile_m + 1))
        if inner is None:
            return nan          # sea, or outside GB
        with zipfile.ZipFile(io.BytesIO(z.read(inner))) as iz:
            asc = [m for m in iz.namelist() if m.lower().endswith(".asc")]
            if not asc:
                return nan
            return read_asc(iz.read(asc[0]).decode("ascii"), self.n)


def read_asc(text, n):
    """ESRI ASCII grid to an (n, n) float32 array, row 0 at the north edge."""
    lines = text.splitlines()
    head, k = {}, 0
    while k < len(lines) and lines[k].split() and lines[k].split()[0].replace("_", "").isalpha():
        key, val = lines[k].split()[:2]
        head[key.lower()] = float(val)
        k += 1
    a = np.array(" ".join(lines[k:]).split(), dtype=np.float32)
    rows, cols = int(head["nrows"]), int(head["ncols"])
    a = a[:rows * cols].reshape(rows, cols)
    if "nodata_value" in head:
        a[a == head["nodata_value"]] = np.nan
    if a.shape != (n, n):
        out = np.full((n, n), np.nan, np.float32)
        out[:min(n, rows), :min(n, cols)] = a[:n, :n]
        a = out
    return a


class DEM:
    """Tries each raster in order, using the first non-NaN value."""

    def __init__(self, rasters):
        self.rasters = rasters

    def ensure_bbox(self, bbox, budget=None):
        for r in self.rasters:
            if r.failed:
                continue
            try:
                r.ensure_bbox(bbox, budget)
            except RuntimeError as e:
                # A rate-limited or unreachable service must not stop the run: the
                # next source in the list (e.g. OS Terrain 50) covers the gap.
                print(f"  [{r.name}] unavailable for this run, using the next source: {e}")
                r.failed = True
                UNAVAILABLE.add(r.name)

    def sample(self, lat, lon):
        out = None
        for r in self.rasters:
            v = r.sample(lat, lon)
            out = v if out is None else np.where(np.isnan(out), v, out)
        return out


class CopernicusRaster:
    """Copernicus GLO-30 (30 m, global, open): one 1-degree GeoTIFF per tile from the public bucket.

    A fallback for countries without a national model in config (Belgium, Lower Saxony). It
    measures the surface, treetops included, so it reads high in forest; use it last in `dem:`.
    """
    URL = "https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/{n}/{n}.tif"
    failed = False
    name = "cop30"

    def __init__(self, cache_dir):
        self.dir = Path(cache_dir) / "cop30"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._tiles = {}

    @staticmethod
    def tile_name(la, lo):
        return (f"Copernicus_DSM_COG_10_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_"
                f"{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM")

    def _tile(self, la, lo):
        key = (la, lo)
        if key in self._tiles:
            return self._tiles[key]
        n = self.tile_name(la, lo)
        path = self.dir / f"{n}.tif"
        if not path.exists():
            r = requests.get(self.URL.format(n=n), timeout=300)
            if r.status_code == 404:          # open sea: no tile
                self._tiles[key] = None
                return None
            if r.status_code != 200:
                raise RuntimeError(f"Copernicus tile {n} answered HTTP {r.status_code}")
            path.write_bytes(r.content)
        import tifffile
        arr = tifffile.imread(path).astype(np.float32)
        arr[arr < -1000] = np.nan
        self._tiles[key] = arr
        return arr

    def ensure_bbox(self, bbox, budget=None):
        s, w, n, e = bbox
        for la in range(math.floor(s), math.floor(n) + 1):
            for lo in range(math.floor(w), math.floor(e) + 1):
                if budget:
                    budget.need(15)
                self._tile(la, lo)

    def sample(self, lat, lon):
        lat = np.atleast_1d(np.asarray(lat, dtype=float))
        lon = np.atleast_1d(np.asarray(lon, dtype=float))
        out = np.full(lat.shape, np.nan)
        la = np.floor(lat).astype(int)
        lo = np.floor(lon).astype(int)
        for a, b in set(zip(la.tolist(), lo.tolist())):
            m = (la == a) & (lo == b)
            try:
                arr = self._tile(a, b)
            except RuntimeError:
                continue
            if arr is None:
                continue
            # the tile's own shape: 3600 rows per degree of latitude, 2400 columns per degree of
            # longitude (1.5 arc-seconds), so the two axes are scaled separately
            nr, nc = arr.shape
            row = np.clip(((a + 1 - lat[m]) * nr).astype(int), 0, nr - 1)
            col = np.clip(((lon[m] - b) * nc).astype(int), 0, nc - 1)
            out[m] = arr[row, col]
        return out


class ArcGISRaster:
    """Wallonia's LiDAR terrain model (MNT, bare earth, 2021-2022), served as an ArcGIS image
    service. Fetched in 0.02-degree tiles at 1500 px (about 1.3 m). A tile that fails raises, and
    the DEM falls back to the next source in `dem:`, so a blocked service costs nothing else.
    """
    SERVICE = ("https://geoservices.wallonie.be/arcgis/rest/services/RELIEF/"
               "WALLONIE_MNT_2021_2022/MapServer/exportImage")
    STEP = 0.02
    PX = 1500
    failed = False
    name = "wal"

    def __init__(self, cache_dir):
        self.dir = Path(cache_dir) / "wal"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._tiles = {}

    def _tile(self, a, b):
        key = (a, b)
        if key in self._tiles:
            return self._tiles[key]
        lat0, lon0 = a * self.STEP, b * self.STEP
        path = self.dir / f"{a}_{b}.tif"
        if not path.exists():
            params = {"bbox": f"{lon0},{lat0},{lon0 + self.STEP},{lat0 + self.STEP}",
                      "bboxSR": 4326, "imageSR": 4326, "size": f"{self.PX},{self.PX}",
                      "format": "tiff", "pixelType": "F32", "f": "image"}
            r = requests.get(self.SERVICE, params=params, timeout=300)
            if r.status_code != 200 or r.content[:2] not in (b"II", b"MM"):
                raise RuntimeError(f"Wallonia MNT tile {a},{b}: HTTP {r.status_code}, "
                                   f"{r.headers.get('Content-Type', '?')}, not a GeoTIFF")
            path.write_bytes(r.content)
        import tifffile
        arr = tifffile.imread(path).astype(np.float32)
        arr[arr < -999] = np.nan
        self._tiles[key] = (arr, lat0, lon0)
        return self._tiles[key]

    def ensure_bbox(self, bbox, budget=None):
        s, w, n, e = bbox
        for a in range(math.floor(s / self.STEP), math.floor(n / self.STEP) + 1):
            for b in range(math.floor(w / self.STEP), math.floor(e / self.STEP) + 1):
                if budget:
                    budget.need(15)
                self._tile(a, b)

    def sample(self, lat, lon):
        lat = np.atleast_1d(np.asarray(lat, dtype=float))
        lon = np.atleast_1d(np.asarray(lon, dtype=float))
        out = np.full(lat.shape, np.nan)
        a = np.floor(lat / self.STEP).astype(int)
        b = np.floor(lon / self.STEP).astype(int)
        for ka, kb in set(zip(a.tolist(), b.tolist())):
            m = (a == ka) & (b == kb)
            try:
                arr, lat0, lon0 = self._tile(ka, kb)
            except RuntimeError:
                continue
            nr, nc = arr.shape
            row = np.clip(((lat0 + self.STEP - lat[m]) / self.STEP * nr).astype(int), 0, nr - 1)
            col = np.clip(((lon[m] - lon0) / self.STEP * nc).astype(int), 0, nc - 1)
            out[m] = arr[row, col]
        return out
