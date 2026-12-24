#!/bin/bash
# Where does Geofabrik's Australia extract redirect to, and does that host answer the runners?
curl -sSIL -m 60 https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf | grep -iE "^HTTP|^location|content-length|last-modified"
curl -sSIL -m 60 -4 https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf | grep -iE "^HTTP|^location|content-length"
