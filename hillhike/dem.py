"""Elevation from WCS services (AHN for the Netherlands, DGM for North Rhine-Westphalia).

Tiles are requested on a fixed grid in the service's own CRS, downsampled
server-side where the service supports it, and cached as .npy files.
"""
import io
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
}

logging.getLogger("tifffile").setLevel(logging.ERROR)

AXIS_LABEL_PAIRS = [("x", "y"), ("X", "Y"), ("E", "N"), ("Long", "Lat")]


class WCSRaster:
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
        for attempt in range(4):
            try:
                r = requests.get(self.url, params=params, timeout=timeout,
                                 headers={"User-Agent": USER_AGENT})
                return r
            except requests.RequestException:
                time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"{self.name}: service unreachable")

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


class DEM:
    """Tries each raster in order, using the first non-NaN value."""

    def __init__(self, rasters):
        self.rasters = rasters

    def ensure_bbox(self, bbox, budget=None):
        for r in self.rasters:
            r.ensure_bbox(bbox, budget)

    def sample(self, lat, lon):
        out = None
        for r in self.rasters:
            v = r.sample(lat, lon)
            out = v if out is None else np.where(np.isnan(out), v, out)
        return out
