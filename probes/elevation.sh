#!/bin/bash
# Probe candidate elevation services for new cities (run in CI; the sandbox can't reach them).
p() { echo "== $1"; curl -s -m 60 -o /tmp/o -w "HTTP %{http_code} %{content_type} %{size_download}B\n" "$2"; head -c 600 /tmp/o | tr -d '\0' | head -c 600; echo; }
# France, IGN Géoplateforme
p "ign wcs caps" "https://data.geopf.fr/wcs?SERVICE=WCS&REQUEST=GetCapabilities&VERSION=2.0.1"
p "ign wcs describe highres" "https://data.geopf.fr/wcs?SERVICE=WCS&VERSION=2.0.1&REQUEST=DescribeCoverage&COVERAGEID=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES"
p "ign wcs getcoverage geotiff" "https://data.geopf.fr/wcs?SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage&COVERAGEID=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&FORMAT=image/geotiff&SUBSET=x(630000,632000)&SUBSET=y(6838000,6840000)&SCALESIZE=x(400),y(400)"
p "ign wms-r bil" "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&STYLES=&CRS=EPSG:2154&BBOX=630000,6838000,632000,6840000&WIDTH=400&HEIGHT=400&FORMAT=image/x-bil;bits=32"
p "ign wms-r geotiff" "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&STYLES=&CRS=EPSG:2154&BBOX=630000,6838000,632000,6840000&WIDTH=400&HEIGHT=400&FORMAT=image/geotiff"
# Flanders, DHMV II DTM 1 m
p "vlaanderen wcs caps" "https://geo.api.vlaanderen.be/el-dtm/wcs?SERVICE=WCS&REQUEST=GetCapabilities"
# Hesse DGM1
p "hessen wcs" "https://www.gds.hessen.de/wcs/he_dgm1/service?SERVICE=WCS&REQUEST=GetCapabilities"
p "hrdem caps" "https://datacube.services.geo.ca/ows/elevation?SERVICE=WCS&REQUEST=GetCapabilities&VERSION=2.0.1"
p "ga caps" "https://services.ga.gov.au/gis/services/DEM_LiDAR_5m_2025/MapServer/WCSServer?SERVICE=WCS&REQUEST=GetCapabilities&VERSION=2.0.1"
pip install -q -r requirements.txt >/dev/null 2>&1; python probes/sample.py
# Geofabrik France regions
curl -s -m 60 -r 0-100 -o /dev/null -w "geofabrik ile-de-france %{http_code}\n" https://download.geofabrik.de/europe/france/ile-de-france-latest.osm.pbf
