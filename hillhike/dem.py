"""Elevation: WCS services (AHN for the Netherlands, DGM for North Rhine-Westphalia,
the Environment Agency's LIDAR composite for England) and OS Terrain 50 for Great Britain.

WCS tiles are requested on a fixed grid in the service's own CRS, downsampled
server-side where the service supports it, and cached as .npy files.
"""
import hashlib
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
    # Canada: NRCan HRDEM mosaic (1-2 m laser DTM), open licence. Its WCS serves the
    # Canada-wide mosaic in the Canada Atlas Lambert projection.
    "hrdem": {
        "kind": "wcs11",        # the wrapper speaks WCS 1.1.1 only
        "url": "https://datacube.services.geo.ca/wrapper/ogc/elevation-hrdem-mosaic",
        "layer": "dtm",
        "epsg": 3979,
        "native_res": 1.0,
    },
    # Australia: Geoscience Australia's 5 m DEM from laser surveys (bare earth), CC BY.
    "ga5m": {
        "url": "https://services.ga.gov.au/gis/services/DEM_LiDAR_5m_2025/MapServer/WCSServer",
        "epsg": 4283,           # served in GDA94 degrees, axes listed as "y x"
        "degrees": True,
        "coverage_hint": "",
        "native_res": 0.00005,
    },
    # France: IGN RGE ALTI (1 m laser / 5 m), bare earth, open licence. The Géoplateforme
    # has no WCS; its raster WMS returns real heights as GeoTIFF (-99999 = no data).
    "ign": {
        "kind": "wms",
        "url": "https://data.geopf.fr/wms-r",
        "layer": "ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES",
        "epsg": 2154,
        "native_res": 1.0,
    },
    # United States: USGS 3DEP (1 m laser where flown, 1/3 arc-second elsewhere), bare
    # earth, public domain, served as an ArcGIS image service. Requested in UTM 18N, which
    # suits the New York area; add a provider per UTM zone for other US cities.
    "usgs18": {
        "kind": "arcgis",
        "url": "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage",
        "epsg": 32618,
        "tile_m": 1000.0,
        "native_res": 1.0,
    },
}

# Credits shown on the overview page, per provider.
CREDITS = {
    "ahn": "AHN", "nrw": "Geobasis NRW",
    "ea": "Environment Agency LIDAR (OGL)", "ea1m": "Environment Agency LIDAR (OGL)",
    "os50": "OS Terrain 50 © Crown copyright",
    "terrarium": "Mapzen Terrain Tiles (AWS)", "terrarium:13": "Mapzen Terrain Tiles (AWS)",
    "ign": "IGN RGE ALTI", "usgs18": "USGS 3DEP", "usgs13": "USGS 3DEP",
    "hrdem": "NRCan HRDEM", "ga5m": "Geoscience Australia",
    "gedtm30": "GEDTM30 (OpenGeoHub, CC BY 4.0)",
    "glo30": "Copernicus DEM GLO-30 © DLR/Airbus",
    "ea10": "Environment Agency LIDAR (OGL)",
    "mapterhorn": "Mapterhorn (mapterhorn.com/attribution)",
}

# Worldwide 30 m models, read as Cloud-Optimized GeoTIFFs (windows only, by range requests).
# GEDTM30 is bare earth (vegetation and buildings removed by a model); GLO-30 is a surface
# model (treetops) and is here only as a baseline for comparisons.
COGS = {
    "gedtm30": ["https://s3.opengeohub.org/global/dtm/v1.2/"
                "gedtm_rf_m_30m_s_20060101_20151231_go_epsg.4326.3855_v1.2.tif"],
    # England: the Environment Agency's national 10 m LIDAR composite, one 5.3 GB download
    # (scripts/fetch_ea10.sh). Read locally, so a region fill makes no requests at all.
    "ea10": ["{cache}/ea10/LIDAR_Composite_10m_DTM_2022.tif"],
    "glo30": "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{ns}{lat:02d}_00_"
             "{ew}{lon:03d}_00_DEM/Copernicus_DSM_COG_10_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM.tif",
}


# Sources that gave up during this process (rate limits). Rasters are made per hotspot,
# so this is what stops every hotspot from waiting out the same retries again.
UNAVAILABLE = set()


def make_raster(name, cache_dir, res=5.0):
    """The raster for one provider name as used in config.yaml (`dem:` lists)."""
    if name == "os50":
        r = Terrain50Raster(cache_dir)
    elif name == "store" or name.startswith("store:"):
        from .elevstore import StoreRaster
        r = StoreRaster(cache_dir, name.partition(":")[2] or None)
    elif name.startswith("mapterhorn"):
        from .elevstore import MapterhornRaster
        r = MapterhornRaster(cache_dir, int(name.split(":")[1]) if ":" in name else 17)
    elif name in COGS:
        r = COGRaster(name, cache_dir)
    elif name.startswith("terrarium"):
        # "terrarium" is zoom 15; "terrarium:13" picks another zoom (13 is as good in England)
        r = TerrariumRaster(cache_dir, zoom=int(name.split(":")[1]) if ":" in name else 15)
    elif name == "usgs13":
        r = USGSTileRaster(cache_dir)
    elif PROVIDERS[name].get("kind") in ("wms", "arcgis", "wcs11"):
        r = MapRaster(name, cache_dir, res=res)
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
        if p.get("degrees"):
            # Geographic CRS: tiles are 0.02° (about 2 km), sampled at the same pixel count.
            n = int(round(tile_m / res))
            tile_m, res = 0.02, 0.02 / n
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
            # SUBSETs are built as (easting, northing); some services list northing first
            if labels[0].lower() in ("y", "lat", "n", "northing"):
                labels = labels[::-1]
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

    def ensure_bbox(self, bbox, budget=None, workers=1):
        """Download all tiles covering bbox (south, west, north, east). workers > 1 asks the
        service for several tiles at once (the elevation store's bulk fills); city builds
        keep one at a time."""
        s, w, n, e = bbox
        xs, ys = self.to_crs.transform([w, e, w, e], [s, s, n, n])
        i0, i1 = int(math.floor(min(xs) / self.tile_m)), int(math.floor(max(xs) / self.tile_m))
        j0, j1 = int(math.floor(min(ys) / self.tile_m)), int(math.floor(max(ys) / self.tile_m))
        todo = [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)
                if not self._tile_path(i, j).exists()]
        if workers > 1 and todo:
            from concurrent.futures import ThreadPoolExecutor
            self._tile(*todo[0])        # alone first: service discovery is not thread-safe
            with ThreadPoolExecutor(workers) as ex:
                for k, _ in enumerate(ex.map(lambda t: self._tile(*t), todo[1:])):
                    if k % 100 == 0:
                        print(f"  [{self.name}] tile {k + 1}/{len(todo)}", flush=True)
            return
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


class MapRaster(WCSRaster):
    """Elevation from services that take a bounding box and a size rather than WCS 2.0
    subsets: an OGC WMS returning GeoTIFF heights (IGN), an ArcGIS image service's
    exportImage (USGS), or WCS 1.1.1 (NRCan). Tiling, caching and sampling are the WCS ones."""

    def __init__(self, name, cache_dir, res=5.0, tile_m=2000.0):
        p = PROVIDERS[name]
        p.setdefault("coverage_hint", "")
        # the USGS service times out (504) on 2 km tiles resampled from 1 m; 1 km ones pass
        super().__init__(name, cache_dir, res=res, tile_m=p.get("tile_m", tile_m))
        if self.tile_m != 2000.0:   # a different tile grid must not reuse 2 km tiles
            self.dir = self.dir.with_name(f"{self.dir.name}_t{int(self.tile_m)}")
            self.dir.mkdir(parents=True, exist_ok=True)
        self.kind = p["kind"]
        self.layer = p.get("layer")

    def _fetch_tile(self, i, j):
        x0, y0 = i * self.tile_m, j * self.tile_m
        x1, y1 = x0 + self.tile_m, y0 + self.tile_m
        if self.kind == "wms":
            params = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
                      "LAYERS": self.layer, "STYLES": "", "CRS": f"EPSG:{self.epsg}",
                      "BBOX": f"{x0},{y0},{x1},{y1}", "WIDTH": self.n, "HEIGHT": self.n,
                      "FORMAT": "image/geotiff"}
        elif self.kind == "wcs11":
            crs = f"urn:ogc:def:crs:EPSG::{self.epsg}"
            params = {"SERVICE": "WCS", "VERSION": "1.1.1", "REQUEST": "GetCoverage",
                      "IDENTIFIER": self.layer, "BoundingBox": f"{x0},{y0},{x1},{y1},{crs}",
                      "GridBaseCRS": crs, "GridOffsets": f"{self.res},-{self.res}",
                      "FORMAT": "image/geotiff"}
        else:
            params = {"bbox": f"{x0},{y0},{x1},{y1}", "bboxSR": self.epsg, "imageSR": self.epsg,
                      "size": f"{self.n},{self.n}", "format": "tiff", "pixelType": "F32",
                      "interpolation": "RSP_BilinearInterpolation", "f": "image"}
        a = self._read(self._get(params, timeout=180))
        if a is not None and a.shape[0] >= self.n and a.shape[1] >= self.n:
            a = a[:self.n, :self.n]     # WCS 1.1 includes both edges: one extra row and column
        if a is None or a.shape != (self.n, self.n):
            return np.full((self.n, self.n), np.nan, np.float32)
        return a.astype(np.float32)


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


USGS13 = ("https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/"
          "n{n:02d}w{w:03d}/USGS_13_n{n:02d}w{w:03d}.tif")


class USGSTileRaster:
    """USGS 3DEP 1/3 arc-second (about 10 m, bare earth) from the staged 1° cloud-optimised
    GeoTIFFs on S3: the steady fallback when the 3DEP image service times out. Only the
    window an area needs is read, through GDAL range requests (rasterio)."""

    failed = False

    def __init__(self, cache_dir):
        self.name = "usgs13"
        self.dir = Path(cache_dir) / "dem_usgs13"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.patches = []           # (array, west, north, dlon, dlat)

    def ensure_bbox(self, bbox, budget=None):
        s, w, n, e = bbox
        for la in range(math.floor(s), math.floor(n) + 1):
            for lo in range(math.floor(w), math.floor(e) + 1):
                # tiles are named by their north-west corner
                url = USGS13.format(n=la + 1, w=-lo)
                tb = (max(s, la), max(w, lo), min(n, la + 1), min(e, lo + 1))
                key = "_".join(f"{v:.4f}" for v in tb)
                path = self.dir / f"{la + 1}_{-lo}_{key}.npz"
                if not path.exists():
                    import rasterio
                    from rasterio.windows import from_bounds
                    for attempt in range(4):
                        try:
                            with rasterio.open(url) as ds:
                                win = from_bounds(tb[1], tb[0], tb[3], tb[2], ds.transform)
                                win = win.round_offsets().round_lengths()
                                a = ds.read(1, window=win, masked=True).astype(np.float32).filled(np.nan)
                                tr = ds.window_transform(win)
                            break
                        except Exception:
                            if attempt == 3:
                                raise RuntimeError(f"usgs13: cannot read {url}")
                            time.sleep(10 * (attempt + 1))
                    a[a < -500] = np.nan
                    np.savez(path, a=a, t=np.array([tr.c, tr.f, tr.a, -tr.e]))
                z = np.load(path)
                west, north, dlon, dlat = z["t"].tolist()
                self.patches.append((z["a"], west, north, dlon, dlat))

    def sample(self, lat, lon):
        lat = np.atleast_1d(np.asarray(lat, float))
        lon = np.atleast_1d(np.asarray(lon, float))
        out = np.full(lat.shape, np.nan)
        for a, west, north, dlon, dlat in self.patches:
            fx = (lon - west) / dlon - 0.5
            fy = (north - lat) / dlat - 0.5
            ok = (fx >= 0) & (fy >= 0) & (fx < a.shape[1] - 1) & (fy < a.shape[0] - 1) & np.isnan(out)
            if not ok.any():
                continue
            x, y = fx[ok], fy[ok]
            c0, r0 = x.astype(int), y.astype(int)
            dx, dy = x - c0, y - r0
            out[ok] = (a[r0, c0] * (1 - dx) * (1 - dy) + a[r0, c0 + 1] * dx * (1 - dy)
                       + a[r0 + 1, c0] * (1 - dx) * dy + a[r0 + 1, c0 + 1] * dx * dy)
class COGRaster:
    """A window of a GeoTIFF per requested bbox, read with rasterio (range requests for
    remote COGs, /vsizip/ for national files downloaded once), cached as .npz with its
    geotransform and CRS. Used for the worldwide 30 m models and England's 10 m composite."""

    failed = False

    def __init__(self, name, cache_dir):
        self.name = name
        self.dir = Path(cache_dir) / f"dem_{name}_v2"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir = Path(cache_dir).resolve()
        self.patches = []           # (array, west, north, dx, dy, epsg)
        self.to_crs = {}

    def _urls(self, bbox):
        s, w, n, e = bbox
        src = COGS[self.name]
        if isinstance(src, list):
            return [u.format(cache=self.cache_dir) for u in src]
        out = []
        for la in range(math.floor(s), math.floor(n) + 1):
            for lo in range(math.floor(w), math.floor(e) + 1):
                out.append(src.format(ns="N" if la >= 0 else "S", lat=abs(la),
                                      ew="E" if lo >= 0 else "W", lon=abs(lo)))
        return out

    def ensure_bbox(self, bbox, budget=None):
        s, w, n, e = bbox
        for url in self._urls(bbox):
            key = hashlib.sha1(f"{url} {s} {w} {n} {e}".encode()).hexdigest()[:16]
            path = self.dir / f"{key}.npz"
            if not path.exists():
                import rasterio
                from rasterio.windows import from_bounds
                with rasterio.open(url) as ds:
                    epsg = ds.crs.to_epsg()
                    xs, ys = Transformer.from_crs(4326, epsg, always_xy=True).transform(
                        [w, e, w, e], [s, s, n, n])
                    l, b, r, t = ds.bounds
                    win = from_bounds(max(min(xs), l), max(min(ys), b), min(max(xs), r),
                                      min(max(ys), t), ds.transform)
                    win = win.round_offsets().round_lengths()
                    a = ds.read(1, window=win, masked=True).astype(np.float32)
                    # GEDTM30 tags its float metres with scale 0.1, which would make them
                    # decimetres; only integer data is really scaled.
                    scale, offset = ds.scales[0] or 1.0, ds.offsets[0] or 0.0
                    if not np.issubdtype(np.dtype(ds.dtypes[0]), np.integer):
                        scale, offset = 1.0, 0.0
                    a = (a * scale + offset).filled(np.nan)
                    tr = ds.window_transform(win)
                    print(f"  [{self.name}] window {a.shape}, scale {scale}, "
                          f"dtype {ds.dtypes[0]}, median {np.nanmedian(a):.1f}")
                np.savez(path, a=a, geo=np.array([tr.c, tr.f, tr.a, -tr.e, epsg]))
            z = np.load(path)
            g = z["geo"]
            self.patches.append((z["a"], *g[:4], int(g[4]) if len(g) > 4 else 4326))

    def sample(self, lat, lon):
        lat, lon = np.atleast_1d(lat).astype(float), np.atleast_1d(lon).astype(float)
        out = np.full(lat.shape, np.nan)
        for a, w0, n0, dx, dy, epsg in self.patches:
            x, y = lon, lat
            if epsg != 4326:
                if epsg not in self.to_crs:
                    self.to_crs[epsg] = Transformer.from_crs(4326, epsg, always_xy=True)
                x, y = self.to_crs[epsg].transform(lon, lat)
            fx, fy = (x - w0) / dx - 0.5, (n0 - y) / dy - 0.5
            m = (fx >= 0) & (fy >= 0) & (fx < a.shape[1] - 1) & (fy < a.shape[0] - 1) & np.isnan(out)
            if not m.any():
                continue
            c0, r0 = np.floor(fx[m]).astype(int), np.floor(fy[m]).astype(int)
            ddx, ddy = fx[m] - c0, fy[m] - r0
            out[m] = (a[r0, c0] * (1 - ddx) * (1 - ddy) + a[r0, c0 + 1] * ddx * (1 - ddy)
                      + a[r0 + 1, c0] * (1 - ddx) * ddy + a[r0 + 1, c0 + 1] * ddx * ddy)
        return out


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


TERRARIUM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


class TerrariumRaster:
    """Mapzen/Tilezen terrain tiles (open, worldwide, PNG-encoded heights on the web
    map grid). The same tiles a phone can fetch, so a search in the browser sees the same
    ground. In England they follow the EA laser data closely (climbing within ~5% on the
    London loops); elsewhere they may fall back to SRTM, which measures treetops."""
    failed = False

    def __init__(self, cache_dir, zoom=15):
        self.name = f"terrarium:{zoom}"
        self.z = zoom          # z15: ~3 m pixels at 51 degrees north
        self.dir = Path(cache_dir) / f"dem_terrarium_{zoom}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.tiles = {}

    def _pix(self, lat, lon):
        n = 2 ** self.z * 256
        fx = (np.asarray(lon) + 180.0) / 360.0 * n
        fy = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n
        return fx - 0.5, fy - 0.5

    def _tile(self, x, y):
        a = self.tiles.get((x, y))
        if a is not None:
            return a
        path = self.dir / f"{x}_{y}.npy"
        if path.exists():
            a = np.load(path)
        else:
            from PIL import Image
            r = requests.get(TERRARIUM_URL.format(z=self.z, x=x, y=y), timeout=60,
                             headers={"User-Agent": USER_AGENT})
            if r.status_code == 404:
                a = np.full((256, 256), np.nan, np.float32)
            else:
                r.raise_for_status()
                c = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGB")).astype(np.float32)
                a = c[..., 0] * 256 + c[..., 1] + c[..., 2] / 256 - 32768
            np.save(path, a)
        self.tiles[(x, y)] = a
        return a

    def ensure_bbox(self, bbox, budget=None):
        s, w, n, e = bbox
        fx, fy = self._pix([n, s], [w, e])
        for x in range(int(fx[0]) // 256, int(fx[1]) // 256 + 1):
            for y in range(int(fy[0]) // 256, int(fy[1]) // 256 + 1):
                self._tile(x, y)

    def sample(self, lat, lon):
        fx, fy = self._pix(np.atleast_1d(lat), np.atleast_1d(lon))
        x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
        dx, dy = fx - x0, fy - y0
        out = np.zeros(len(fx))
        for ox, oy, wgt in ((0, 0, (1 - dx) * (1 - dy)), (1, 0, dx * (1 - dy)),
                            (0, 1, (1 - dx) * dy), (1, 1, dx * dy)):
            px, py = x0 + ox, y0 + oy
            v = np.empty(len(fx))
            tx, ty = px // 256, py // 256
            for t in set(zip(tx.tolist(), ty.tolist())):
                m = (tx == t[0]) & (ty == t[1])
                v[m] = self._tile(*t)[py[m] % 256, px[m] % 256]
            out += wgt * v
        return out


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
