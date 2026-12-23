#!/bin/bash
# Probe candidate elevation services for new cities (run in CI; the sandbox can't reach them).
p() { echo "== $1"; curl -s -m 60 -o /tmp/o -w "HTTP %{http_code} %{content_type} %{size_download}B\n" "$2"; head -c 600 /tmp/o | tr -d '\0' | head -c 600; echo; }
# France, IGN Géoplateforme
# Flanders, DHMV II DTM 1 m
# Hesse DGM1
pip install -q -r requirements.txt >/dev/null 2>&1; python probes/sample.py
# Geofabrik France regions
curl -s -m 60 -r 0-100 -o /dev/null -w "geofabrik ile-de-france %{http_code}\n" https://download.geofabrik.de/europe/france/ile-de-france-latest.osm.pbf
