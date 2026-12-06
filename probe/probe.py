"""Probe elevation endpoints from the cloud runner and record what each answers.

Writes probe/out/results.txt. Each line is one request: status, content type, size, and the
first bytes or a short summary, so the next step can be chosen from real answers.
"""
import json
import sys
from pathlib import Path

import requests
from pyproj import Transformer

OUT = Path("probe/out")
OUT.mkdir(parents=True, exist_ok=True)
lines = []


def note(label, r):
    head = r.content[:12]
    kind = "tiff" if head[:2] in (b"II", b"MM") else ("png" if head[:4] == b"\x89PNG" else "other")
    snippet = "" if kind != "other" else r.text[:160].replace("\n", " ")
    lines.append(f"{label}\n    HTTP {r.status_code}, {r.headers.get('Content-Type', '?')}, "
                 f"{len(r.content)} bytes, kind={kind} {snippet}")


def get(label, url, **kw):
    try:
        r = requests.get(url, timeout=120, **kw)
        note(label, r)
        return r
    except Exception as e:  # network error: record and go on
        lines.append(f"{label}\n    ERROR {type(e).__name__}: {str(e)[:200]}")
        return None


BASE = "https://geoservices.wallonie.be/arcgis/rest/services/RELIEF/WALLONIE_MNT_2021_2022"
lat0, lon0, step = 50.44, 6.04, 0.02
bbox4326 = f"{lon0},{lat0},{lon0 + step},{lat0 + step}"
to_3812 = Transformer.from_crs("EPSG:4326", "EPSG:3812", always_xy=True)
to_31370 = Transformer.from_crs("EPSG:4326", "EPSG:31370", always_xy=True)
x0, y0 = to_3812.transform(lon0, lat0)
x1, y1 = to_3812.transform(lon0 + step, lat0 + step)
bbox3812 = f"{min(x0, x1)},{min(y0, y1)},{max(x0, x1)},{max(y0, y1)}"
x0, y0 = to_31370.transform(lon0, lat0)
x1, y1 = to_31370.transform(lon0 + step, lat0 + step)
bbox31370 = f"{min(x0, x1)},{min(y0, y1)},{max(x0, x1)},{max(y0, y1)}"

get("MapServer ?f=json", f"{BASE}/MapServer?f=json")
get("ImageServer ?f=json", f"{BASE}/ImageServer?f=json")
r = get("MapServer/layers ?f=json", f"{BASE}/MapServer/layers?f=json")
get("WMS GetCapabilities", f"{BASE}/MapServer/WMSServer?service=WMS&request=GetCapabilities")
get("WCS GetCapabilities", f"{BASE}/MapServer/WCSServer?service=WCS&request=GetCapabilities")

common = {"size": "1500,1500", "f": "image", "imageSR": "4326"}
for label, params in [
    ("exportImage tiff 4326 F32", {"bbox": bbox4326, "bboxSR": 4326, "format": "tiff", "pixelType": "F32"}),
    ("exportImage tiff 4326 no pixelType", {"bbox": bbox4326, "bboxSR": 4326, "format": "tiff"}),
    ("exportImage png32 4326", {"bbox": bbox4326, "bboxSR": 4326, "format": "png32"}),
    ("exportImage tiff 3812 F32", {"bbox": bbox3812, "bboxSR": 3812, "format": "tiff", "pixelType": "F32", "imageSR": 3812}),
    ("exportImage tiff 31370 F32", {"bbox": bbox31370, "bboxSR": 31370, "format": "tiff", "pixelType": "F32", "imageSR": 31370}),
]:
    p = {**common, **params}
    p.pop("imageSR", None) if "imageSR" in params else None
    get(f"MapServer {label}", f"{BASE}/MapServer/exportImage", params=p)
    get(f"ImageServer {label}", f"{BASE}/ImageServer/exportImage", params=p)

# FABDEM on Zenodo: which files does the record hold?
try:
    rec = requests.get("https://zenodo.org/api/records/14511570", timeout=120).json()
    files = [(f["key"], f.get("size")) for f in rec.get("files", [])][:20]
    lines.append(f"zenodo 14511570 title: {rec.get('metadata', {}).get('title')}")
    for k, s in files:
        lines.append(f"    file {k} {s} bytes")
except Exception as e:
    lines.append(f"zenodo 14511570 ERROR {type(e).__name__}: {str(e)[:200]}")

# Lower Saxony open data: find DGM links on the portal pages
for url in ["https://opengeodata.lgln.niedersachsen.de/", "https://opendata.lgln.niedersachsen.de/doku.php?id=start"]:
    r = get(f"LGLN portal {url}", url)
    if r is not None and r.ok:
        import re
        hits = sorted(set(re.findall(r'href="([^"]*(?:dgm|DGM|dom|DOM)[^"]*)"', r.text)))[:15]
        for h in hits:
            lines.append(f"    link {h}")

(OUT / "results.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
