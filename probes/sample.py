"""Raw GetCoverage tries for the Canadian and Australian services (run in CI)."""
import io
import requests
import numpy as np
import tifffile

def show(tag, url, params):
    try:
        r = requests.get(url, params=params, timeout=120)
    except Exception as e:
        print(tag, "ERR", e); return
    ct = r.headers.get("content-type", "")
    print(f"{tag}: {r.status_code} {ct} {len(r.content)}B")
    if "tiff" in ct:
        try:
            a = tifffile.imread(io.BytesIO(r.content)).astype(float)
            print("   shape", a.shape, "min", np.nanmin(a), "max", np.nanmax(a))
        except Exception as e:
            print("   tiff read failed", e)
    else:
        print("  ", r.text[:400].replace("\n", " "))

GA = "https://services.ga.gov.au/gis/services/DEM_LiDAR_5m_2025/MapServer/WCSServer"
base = {"service": "WCS", "version": "2.0.1", "request": "GetCoverage", "coverageId": "Coverage1",
        "format": "image/tiff"}
show("ga plain", GA, list(base.items()) + [("subset", "y(-37.88,-37.86)"), ("subset", "x(145.34,145.36)")])
show("ga scale", GA, list(base.items()) + [("subset", "y(-37.88,-37.86)"), ("subset", "x(145.34,145.36)"),
                                         ("scalesize", "x(400),y(400)")])
show("ga lat/long", GA, list(base.items()) + [("subset", "Lat(-37.88,-37.86)"), ("subset", "Long(145.34,145.36)")])
show("ga wcs1", GA, {"service": "WCS", "version": "1.0.0", "request": "GetCoverage", "coverage": "1",
                     "crs": "EPSG:4283", "bbox": "145.34,-37.88,145.36,-37.86", "width": 400,
                     "height": 400, "format": "GeoTIFF"})

HR = "https://datacube.services.geo.ca/wrapper/ogc/elevation-hrdem-mosaic"
# Hamilton escarpment, EPSG:3979 bbox around (43.34, -79.91)
from pyproj import Transformer
x, y = Transformer.from_crs(4326, 3979, always_xy=True).transform(-79.91, 43.34)
x0, y0 = round(x) - 1000, round(y) - 1000
show("hrdem wcs1.1.1", HR, {"service": "WCS", "version": "1.1.1", "request": "GetCoverage",
     "identifier": "dtm", "BoundingBox": f"{x0},{y0},{x0+2000},{y0+2000},urn:ogc:def:crs:EPSG::3979",
     "format": "image/geotiff", "GridBaseCRS": "urn:ogc:def:crs:EPSG::3979", "GridOffsets": "5,-5"})
show("hrdem wcs1.0", HR, {"service": "WCS", "version": "1.0.0", "request": "GetCoverage",
     "coverage": "dtm", "crs": "EPSG:3979", "bbox": f"{x0},{y0},{x0+2000},{y0+2000}",
     "width": 400, "height": 400, "format": "image/geotiff"})
show("hrdem wms", HR, {"service": "WMS", "version": "1.3.0", "request": "GetMap", "layers": "dtm",
     "styles": "", "crs": "EPSG:3979", "bbox": f"{x0},{y0},{x0+2000},{y0+2000}",
     "width": 400, "height": 400, "format": "image/tiff"})
