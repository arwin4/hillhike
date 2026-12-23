# Elevation store

Status, December 2026: built and checked on one region (Gelderland plus the Reichswald,
release `elevation-v1`), not yet used by the city builds or the phone network tiles.

## Why

Every build asked the national services for elevation as it went: slow, rate-limited (the
Environment Agency answers 429 from the cloud), unreachable from some sandboxes, and repeated
for every city and every rebuild. The phone search makes it worse: it needs heights for any
start point. So elevation is now fetched once per region, ahead of time, into a store of our
own, and everything else reads from that store.

## Design

1. **What is stored:** bare-earth heights only (terrain, not treetops), from the best open
   source per place: national laser data first, a worldwide bare-earth model where there is
   none.
2. **Format:** one [PMTiles](https://github.com/protomaps/PMTiles) archive per region
   (`elevation-<region>.pmtiles`). Inside: Web Mercator XYZ tiles at zoom 15, 256 px (about
   3 m at 52° N, 4.8 m at the equator; the search samples every 5 m), heights in the Mapbox
   terrain-RGB encoding (0.1 m steps), lossless PNG. One file per region means no millions of
   small objects; PMTiles is read with HTTP range requests, so a build reads only the tiles it
   needs. The same archive is also a MapLibre `raster-dem` source (hillshade or 3D terrain
   from laser data) if the site ever wants it.
3. **Filling:** `python -m hillhike.elevstore build <region>` in CI (workflow "Build elevation
   store"). Regions and their sources, in priority order per pixel, are in
   `elevation/regions.yaml`. The sources are the `dem.py` providers, so every national
   provider added for a city build can fill the store as well.
4. **Storage:** GitHub release `elevation-v1`, one asset per region (at most 2 GiB each, so
   a region stays under about 60,000 km²). Free. The repository is private, so reading needs
   a token (`GITHUB_TOKEN` in Actions, `GH_TOKEN` elsewhere): assets are fetched through the
   API, which redirects to a signed URL that takes range requests. That also works from the
   Claude sandbox, which cannot reach the national services themselves.
5. **Reading:** the `dem.py` provider `store` (every region) or `store:<region>`: range
   requests to the release asset, or a local copy in `<cache>/elevation/`, with a per-tile
   cache. A city profile uses `dem: [store, <national provider>]`, so a gap in the store falls
   back to the live service.
6. **Phones never get raw elevation.** The phone network tiles (docs/mobile-search.md) are
   built from the store, with heights baked into each path. That keeps the download small
   (about 2 KB per km² for paths plus heights, against about 40 KB per km² for the raster) and
   means the phone needs no elevation source at all.

## Sources and licences (commercial use)

| Source | Area | Kind | Licence | Commercial |
|---|---|---|---|---|
| AHN | Netherlands | laser, 0.5 m | CC0 | yes |
| Geobasis NRW DGM1 | North Rhine-Westphalia | laser, 1 m | dl-de/zero-2.0 | yes |
| Environment Agency LIDAR composite | England | laser, 1–2 m | OGL v3 | yes, with attribution |
| OS Terrain 50 | Great Britain | 50 m | OGL v3 | yes, with attribution |
| IGN RGE ALTI | France | laser/radar, 1–5 m | Licence Ouverte 2.0 | yes, with attribution |
| USGS 3DEP | United States | laser, 1 m / 10 m | public domain | yes |
| NRCan HRDEM | Canada | laser, 1–2 m | Open Government Licence – Canada | yes, with attribution |
| Geoscience Australia 5 m | Australia (parts) | laser | CC BY 4.0 | yes, with attribution |
| **GEDTM30** (OpenGeoHub) | worldwide | 30 m, bare earth (model) | CC BY 4.0 | yes, with attribution |
| Copernicus GLO-30 | worldwide | 30 m, surface (treetops) | Copernicus DEM licence | yes; baseline only |
| Mapzen/AWS Terrain Tiles | worldwide | mixed, surface | attribution per source | yes; area scan only |
| FABDEM, free FathomDEM | worldwide | 30 m, bare earth | non-commercial | **no**, not used |

GEDTM30 is the worldwide fallback because it is the only open bare-earth model at 30 m that
allows commercial use. In tree cover over 50% its paper reports 3.7 m RMSE against 5.1 m for
Copernicus GLO-30. At 30 m it cannot see small slopes, so it is a fallback, never the source
where laser data is open. Most of Europe, North America and Australia's cities have open laser
data; add a `dem.py` provider per country as cities need them.

## Measured on Gelderland + Reichswald

Region `gelderland`: 51.70–52.30° N, 5.40–6.25° E (3,883 km²), AHN, then NRW east of
5.85° E, then GEDTM30 for gaps (AHN has none under buildings and water).

1. **The store keeps the laser data:** read back along the test transects, it is within
   2–3 cm on average of AHN/NRW, and climbing is within 1% on all five squares.
2. **Pixel shares:** AHN 84.5%, NRW 8.7%, GEDTM30 6.8% (water, buildings, outside both).
3. **Time:** 56 min to fetch (AHN 36, NRW 19), 14–18 min to encode. A rebuild with the raw
   tiles in the Actions cache takes about 20 min.

Climbing along ten 2 km transects per square (`scripts/check_elevation.py`), against the
laser data; the Terrain Tiles column is from docs/mobile-search.md:

| square | laser | store | GEDTM30 | GLO-30 | Terrain Tiles |
|---|---|---|---|---|---|
| Posbank (forest) | 709 m | −0% | −15% | −1% | −39% |
| Hoog Soeren (forest) | 381 m | +1% | +31% | +65% | +3% |
| Amerongen (forest) | 204 m | −1% | +24% | +91% | +27% |
| Nijmegen hills | 313 m | +0% | +1% | +47% | −33% |
| Reichswald (forest) | 320 m | +0% | +38% | +57% | −16% |
| mean bias | | 0.00 m | −0.3 m | +5.9 m | +4.4 m |

GEDTM30 is unbiased (−0.3 m, so the trees are gone, unlike GLO-30's +6 m) but noisy at 30 m:
climbing is off by up to about a third either way. So it fills gaps and covers countries
without open laser data, and loops scored on it should say so; it is not a substitute for
laser data where that is open.

## Sizes and cost

Measured: 118 MB for 3,883 km², about 31 KB per km² (18 KB per tile). Lossless WebP would be
72% of that (13 KB per tile); PNG stays the default for now because every tool reads it.

| coverage | land area | store (PNG) |
|---|---|---|
| Netherlands | 34,000 km² | about 1 GB, in a few regions |
| England | 130,000 km² | about 4 GB |
| 100 km around each of the ten planned cities | about 300,000 km² | about 9 GB |
| all of Europe | 10 million km² | about 300 GB |

Costs:

1. **Storage:** GitHub releases, free. Nothing here needs money yet.
2. **Building:** GitHub Actions minutes. The repository is private, so minutes beyond the
   plan's monthly allowance cost about $0.008 per minute (about $0.50 per hour of building).
   A region of 4,000 km² takes about 1.2 hours the first time; the Netherlands about 6 hours in
   all, England more because the Environment Agency rate-limits.
3. **Only if browsers ever read the store directly** (for example a laser-data hillshade on the
   map): GitHub release assets cannot be fetched from a web page, so it would go to Cloudflare R2
   (10 GB free, then about $0.015–0.019 per GB per month, no charge for downloads; 100 GB is
   under $2 a month). Render, which hosts the site, is not suited to serving gigabytes of tiles.
   The phone search does not need this: its network tiles carry the heights.

## Mapterhorn (checked December 2026)

[Mapterhorn](https://mapterhorn.com) publishes worldwide terrain tiles (terrarium encoding,
512 px, WebP) that blend open national laser data with Copernicus GLO-30 where there is
none: one planet archive to zoom 12, then one archive per zoom-6 square for zoom 13–18,
about 10 TiB in all. Mirrored on source.coop (S3), which the sandbox can reach. 134 sources,
each listed with its licence in its attribution.json; Mapterhorn adds no licence of its own,
allows commercial use and self-hosting (FAQ), and asks for a link to
mapterhorn.com/attribution.

Highest zoom with tiles at a hilly spot near each city (z15+ means laser data):

| place | zoom | source |
|---|---|---|
| Nijmegen hills, Maastricht | 16 | AHN5 5 m |
| Posbank, Hoog Soeren, Arnhem, Utrechtse Heuvelrug | 14 | GLO-30 (AHN5 not there yet) |
| Bergisches Land, Ruhr hills | 16 | NRW DGM1 |
| Box Hill, Clent Hills | 16 | EA composite 1 m |
| Fontainebleau, Vexin | 16–17 | IGN RGE ALTI |
| Hudson Highlands | 16 | USGS 3DEP 1 m |
| Oak Ridges, Niagara Escarpment | 15 | NRCan HRDEM 2 m |
| Dandenongs (Melbourne) | 14 | not laser at this spot |
| Ardennes | 17 | Wallonia 0.5 m |

Against the laser data (same transects and loops as above): Nijmegen bias +0.03 m and climbing
−1%, Reichswald −0.04 m and −0%; Posbank +5.5 m and −6%, Hoog Soeren +5.8 m and +49%,
Amerongen +3.0 m and +77% (that is GLO-30's tree bias); the nine London loops +4.8%, the same
as the EA 10 m and 2 m data give against those GPX heights.

So: provider `mapterhorn` (`mapterhorn:<z>` caps the zoom) reads it directly, highest zoom
first, and is the source to use wherever it has laser data, which removes the need to fill
most regions ourselves. Our own store stays for the Netherlands (AHN 0.5 m) and any place
where Mapterhorn falls back to GLO-30 and a national service exists. FABDEM is CC BY-NC-SA 4.0
(non-commercial, share-alike), so it is not used.

## Filling regions cheaply

A region of 4,000 km² took about 75 minutes of Actions time the first time (Gelderland), and
the repository's monthly allowance is shared with the city builds. So:

1. **National files instead of web services where a country offers one.** England's 10 m
   composite is one 5.3 GB download (`scripts/fetch_ea10.sh`, provider `ea10`); filling from
   it makes no requests at all, and it works from the Claude sandbox, so it costs no Actions
   minutes. On the nine London pilot loops it gives 4.5% more climbing than the 2 m composite
   (+3% to +9% per loop, mean absolute height difference 1.2 m), about the same as the terrain
   tiles at zoom 13. The EA's 2 m WCS answers 429 from the sandbox.
2. **Several requests at once** for web services (`workers`, default 4) and **all cores for
   encoding** (`processes`), with PNG level 6 instead of 9 (ten times faster, 10% larger).
   South-east England (16,800 km², about 32,000 tiles) should encode in about half an hour on
   four cores.
3. Build in the sandbox where the sources are reachable from it (`GH_TOKEN=$(gh auth token)`
   for the release upload); use the workflow only for services the sandbox can't reach (AHN,
   NRW, GEDTM30, unless those hosts are allowed in the environment).

## What changes for other work

1. City builds: once a city's region is in the store, its profile switches to
   `dem: [store, <national>]`. No more live elevation downloads during a search.
2. Phone network tiles: built from the store in CI; heights are baked into the paths.
3. New country: add its provider to `dem.py`, a region to `elevation/regions.yaml`, run the
   workflow.
