#!/bin/sh
# England's 10 m LIDAR composite (Environment Agency, OGL v3) as one file, for the `ea10`
# elevation provider: a 5.3 GB zip holding a tiled 5.7 GB GeoTIFF. Usage: scripts/fetch_ea10.sh <cache_dir>
set -e
dir="${1:-cache_elev}/ea10"
mkdir -p "$dir"
[ -f "$dir/LIDAR_Composite_10m_DTM_2022.tif" ] && exit 0
curl -sSL --retry 4 -o "$dir/ea10.zip" \
  "https://environment.data.gov.uk/api/file/download?fileDataSetId=ac3682a1-1ead-4478-8a2d-d8402ef9ead0&fileName=LIDAR_Composite_10m_DTM_2022.zip"
unzip -o -q "$dir/ea10.zip" -d "$dir"
rm "$dir/ea10.zip"
