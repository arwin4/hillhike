#!/bin/bash
# Probe alternative OSM extract providers for Melbourne (Geofabrik refuses the runners).
# HEAD requests and the small boundary files only; no extract is downloaded here.
for u in \
  https://download.bbbike.org/osm/bbbike/Melbourne/Melbourne.osm.pbf \
  https://download.bbbike.org/osm/bbbike/Melbourne/Melbourne.poly \
  https://download.openstreetmap.fr/extracts/oceania/australia/victoria-latest.osm.pbf \
  https://download.openstreetmap.fr/extracts/oceania/australia-latest.osm.pbf \
  https://download.openstreetmap.fr/extracts/oceania/australia/ \
  https://download.openstreetmap.fr/extracts/oceania/ \
  https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf ; do
  echo "== $u"
  curl -sSI -m 30 "$u" | grep -iE "^HTTP|content-length|last-modified" || echo "(no answer)"
done
echo "== BBBike Melbourne boundary"
curl -sS -m 30 https://download.bbbike.org/osm/bbbike/Melbourne/Melbourne.poly | head -20
echo "== openstreetmap.fr oceania/australia listing"
curl -sS -m 30 https://download.openstreetmap.fr/extracts/oceania/australia/ | grep -oE 'href="[^"]+\.osm\.pbf"' | head -20
curl -sS -m 30 https://download.openstreetmap.fr/extracts/oceania/ | grep -oE 'href="[^"]+"' | head -30
