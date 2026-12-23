#!/bin/bash
# Probe candidate elevation services for Melbourne (run in CI; the sandbox can't reach them).
# Mapterhorn only has GLO-30 (treetops) around Melbourne, so a bare-earth source is needed.
pip install -q -r requirements.txt >/dev/null 2>&1
B=https://services.ga.gov.au/gis/rest/services
echo "== GA catalogue (elevation services)"
curl -s -m 60 "$B?f=json" | python -c "import json,sys; d=json.load(sys.stdin); print(d.get('folders')); [print(s) for s in d.get('services',[]) if any(k in s['name'].lower() for k in ('dem','elev','lidar','height'))]"
for f in Elevation Topography; do curl -s -m 60 "$B/$f?f=json" | python -c "import json,sys; d=json.load(sys.stdin); [print('$f', s) for s in d.get('services',[])]" 2>/dev/null; done
# Mt Dandenong summit 633 m, Flinders Peak (You Yangs) 348 m, Mt Macedon 1001 m
for svc in DEM_LiDAR_5m_2025/ImageServer DEM_LiDAR_5m_2025/MapServer DEM_SRTM_1Second_Hydro_Enforced_2024/ImageServer DEM_SRTM_1Second_2024/ImageServer DEM_SRTM_1Second_Hydro_Enforced/MapServer Elevation/DEM_LiDAR_5m/ImageServer; do
  for pt in "145.3549,-37.8326" "144.4200,-37.9500" "144.5850,-37.3830"; do
    echo "== $svc identify $pt"
    curl -s -m 20 "$B/$svc/identify?geometry=$pt&geometryType=esriGeometryPoint&sr=4326&returnGeometry=false&returnCatalogItems=false&f=json&tolerance=1&mapExtent=144,-38,146,-37&imageDisplay=400,400,96&layers=all" | head -c 400; echo
  done
done
python probes/sample.py
