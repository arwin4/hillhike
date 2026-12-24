# hillhike

Generates loop hikes with as much climbing as possible in the hilly parts of the eastern
Netherlands and the German border region. Output: one GPX file per loop plus an overview page
(`out/index.html`) with a built-in relief map, elevation profiles, sorting and GPX downloads.

What makes a loop acceptable (all configurable in `config.yaml`):

1. It is a closed loop of 15–30 km from a free car park or train station.
2. At most 10% of it is paved.
3. No section is walked twice, in either direction.
4. It does not zigzag up and down the same hill or run alongside itself for long stretches.
5. The final list is varied: at most 3 loops per area, spread over length bands, with little
   overlap between loops.

## Quick start

Python 3.10+ is required. Everything else is installed from `requirements.txt`.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m hillhike fetch     # downloads the OpenStreetMap extracts (about 600 MB, once)
.venv/bin/python -m hillhike run       # builds everything; first run about 1.5 hours
open out/index.html                     # or double-click it
```

There are two profiles:

1. `config.yaml`: a curated list of the best 15–30 km loops, at most 10% paved.
2. `catalogue.yaml`: a broad catalogue of 10–50 km loops, up to 30% paved and without drive-time
   limits, which the overview page filters in the browser by length, paving, climbing and area.
   Run it with `python -m hillhike run --config catalogue.yaml`; it writes to `out_catalogue/`.
   Each profile keeps its own cached results.

Other commands:

```
.venv/bin/python -m hillhike run --only Posbank      # just the areas whose name contains "Posbank"
.venv/bin/python -m hillhike score some-route.gpx    # rate any GPX with the same metrics
.venv/bin/python -m hillhike surface                 # add the surface per stretch (paved, gravel, earth; recorded or guessed) to out/routes.js
.venv/bin/python -m pytest tests                     # quick checks of the metrics
```

The first run downloads elevation tiles for every area (a few minutes per area) and searches
each area (3–5 minutes per area on a laptop). Everything is cached in `cache/`, so later runs
only redo what your configuration changes affect (see "Caching" below).

## Data sources and what needs internet

| Data | Source | Used for | Licence |
|---|---|---|---|
| Paths, surfaces, car parks, stations, land cover, place names | OpenStreetMap via Geofabrik extracts | path network and background map | ODbL: credit "© OpenStreetMap contributors" |
| Elevation, Netherlands | AHN 0.5 m terrain model, PDOK WCS service | climbing, relief shading | CC0 |
| Elevation, North Rhine-Westphalia | Geobasis NRW DGM 1 m, WCS service | same, for the German side | dl-de/zero-2-0 |
| Drive times | public OSRM demo server | drive-time filter on start points | demo server: light use only |

Network hosts the tool contacts: `download.geofabrik.de`, `service.pdok.nl`, `www.wcs.nrw.de`,
`router.project-osrm.org`, and only if no extracts are configured, `overpass-api.de` (the public
Overpass server asks automated tools to use extracts instead, so prefer `fetch`). The overview
page itself works offline; Leaflet is bundled with it.

In the cloud builds, `HILLHIKE_OSM_MIRROR=<owner/repo>` makes `fetch` try that repository's release
`osm-<year>w<week>` first, and with `HILLHIKE_OSM_MIRROR_UPLOAD=1` (plus `GH_TOKEN`) it adds what it had
to get from Geofabrik, so each extract is downloaded from Geofabrik once a week, not once per job.

## Configuration

All settings are in `config.yaml`, with a comment on each. The groups:

1. **`hotspots`**: the areas searched. Each has a centre, a radius for start points, the
   elevation sources to use and optionally its own drive-time limit. A profile can instead find
   them from the terrain with **`auto_hotspots`** (region, relief threshold, station and distance
   limits; see `hillhike/scan.py`). `python -m hillhike scan --config london.yaml` lists the areas
   found, and checks any hand-picked `reference` areas against them. `detect_dem` picks the
   elevation used to find areas: `os50` (Great Britain) or `terrarium:11` (worldwide Terrain Tiles at zoom 11,
   which read about 1.2× the os50 relief, so raise `min_relief_m` to match); `sea_below_m` treats
   lower heights as sea. City profiles: `london.yaml`, `cologne.yaml`, `ruhr.yaml`,
   `birmingham.yaml`, `randstad.yaml`, `paris.yaml`, `newyork.yaml`, `toronto.yaml`; the "Build city loops" workflow runs them in the cloud.
   found, and checks any hand-picked `reference` areas against them. The elevation source
   `store` reads our own prepared heights (`elevation/regions.yaml`, docs/elevation-store.md)
   instead of asking the national services during a build.
2. **`constraints`**: hard rules (length range, paved share). Loops breaking them are never listed.
3. **`score`**: how loops are ranked. Score = climbing − `per_km` × km − penalties for walking
   alongside an earlier part of the loop, for running 40–100 m beside one (`per_parallel_m`), and
   for climbing the same summit twice, plus `per_scenic_km` for each km through woods, heath,
   water or nature reserves (from OpenStreetMap areas in the extracts).
4. **`metrics`**: how climbing, "alongside", "parallel path" (`parallel_radius_m`) and "same
   summit" are measured. `search.scenery_discount` makes the router prefer scenic edges.
5. **`surface_weights`**: how strongly the router prefers unpaved paths. `untagged_footway:
   unpaved` reads footways without a surface tag as unpaved (North American park trails).
6. **`search`**: how much effort goes into each area.
7. **`selection`**: how the final list is picked from all loops found. `length_classes` ranks
   short, medium and long loops apart (one per area per class, `max_per_class`), and
   `min_score_ref_km` scales the `min_score` floor with loop length.
8. **`tiles`** (in `london.yaml`): the region, elevation source and Geofabrik extracts for the
   network tiles that the search on the phone uses. `python -m hillhike tiles --config london.yaml`
   writes them to `site/tiles/<name>/`; the "Build network tiles" workflow does it in CI.
9. **Map background** (environment, not `config.yaml`): set `HILLHIKE_MAPBOX_TOKEN` to a Mapbox public
   (`pk.`) token when running `python -m hillhike run`. The overview page then uses Mapbox outdoors tiles
   everywhere, with the built-in relief as fallback. Without it, the page uses the built-in relief only.
   Keep the token out of the repository; a URL-restricted token is safer for a published site.

### Common changes

**Longer (or shorter) loops**, for example 30–45 km:

1. Set `constraints.min_km: 30` and `max_km: 45`.
2. Check `score.per_km` (18 m per km). In a test with 30–45 km at Posbank the defaults worked;
   the best loop was 38 km with 843 m of climbing. In flatter areas long loops collect climbing
   at a lower rate, and lowering it to around 12 keeps them competitive.
3. Check `selection.min_score`. It is in the same units as the score, and the current value
   (−136) was the weakest loop of the 15–30 km list. Use `null` to list everything that meets
   the hard rules, then pick a floor after looking at the scores printed by `run`.
4. Optionally raise `margin_km`. The path network already grows with `max_km` (it extends
   `max_km / 5` beyond the start radius), but for very long loops a larger margin gives the
   search more room.
5. Run. The new length range invalidates the cached loops and, if the margin changes, the cached
   path networks, so expect a full first run again.

**A new area:** add a line under `hotspots` (name, lat, lon, `r_km`, `dem`). If it lies outside
the four extracts, add its Geofabrik region under `geofabrik` and its file under `pbf_files`, then
run `fetch` again. Elevation outside the Netherlands and NRW is not supported yet (see
"Limitations").

**Stricter or looser on paving:** change `constraints.max_paved_frac`. To make the router itself
avoid paving harder, raise `surface_weights.paved`.

**A different home or drive limit:** `home`, `max_drive_min`, or `max_drive_min` per area (`null`
means no limit).

**More or fewer loops in the list:** `selection.count`, `max_per_region`, `band_km`,
`max_overlap`, `min_score`, `min_gain_per_km`, and `one_per_band: false` to allow several loops of
similar length per area.

**No drive times:** `drive_times: false` skips the drive-time lookups (and so the drive limits).

**Better loops at the cost of run time:** raise `search.trials_per_start` and `improve_iters`.

**Areas inside a city:** an area with more paths than `search.max_area_ways` (150,000) is left out:
it is a city district rather than hiking country, and it would exhaust a cloud runner's memory.

**Faster search:** `search.engine: rust` runs the same search in the Rust core (`core/`, built
with cargo on first use), about 5.8× faster. Python measures every loop it returns again, so the
scores, rules and export are unchanged. With `trials_per_start: 20` it finds loops as good as or
better than Python at 10, in about a third of the time (docs/mobile-search.md).

## Caching

Every file in `cache/` carries a hash of the settings it was built from, so changing
`config.yaml` never silently reuses stale results:

| You change | What is rebuilt |
|---|---|
| area centre, `r_km`, `margin_km`, or `max_km` beyond `margin_km × 5` | paths and network for that area |
| `surface_weights`, `dem_resolution_m`, drive limits, `home`, `starts_per_hotspot` | network and start points |
| `constraints`, `score`, `metrics`, `search` | the loop search |
| `selection`, `title` | nothing; only the list and page are rewritten |

Elevation tiles and the extract contents are cached per tile and per area and are reused across
changes. Old cache files are left behind; delete `cache/` (several GB) to reclaim the space,
at the cost of a full first run.

## Code layout

| File | Role |
|---|---|
| `hillhike/cli.py` | commands, per-area pipeline, caching, start-point choice, export |
| `hillhike/pbf.py` | reads paths, car parks, stations and places from the `.osm.pbf` extracts |
| `hillhike/osm.py` | Overpass fallback when no extracts are configured |
| `hillhike/dem.py` | elevation: AHN, NRW, EA, IGN, USGS and NRCan services, OS Terrain 50, the worldwide terrain tiles, GEDTM30 and our store |
| `hillhike/elevstore.py` | the elevation store: builds a region's PMTiles archive, reads it back (`store`) |
| `hillhike/scan.py` | finds hilly areas from OS Terrain 50 or the terrain tiles and the railway stations, for `auto_hotspots` |
| `hillhike/surface.py` | matches each finished loop to the OSM ways and stores its surface per stretch (recorded or guessed) |
| `hillhike/graph.py` | path network: surfaces, elevation profiles, spatial index |
| `hillhike/search.py` | loop construction and improvement, including the GRASP detour move |
| `hillhike/route.py` | metrics (climbing, paved share, revisits, parallel paths, scenery, repeated summits) and score |
| `hillhike/scenery.py` | woods, heath, water and nature-reserve areas from the extracts, and the point-in-area test |
| `hillhike/select.py` | picks the varied final list |
| `hillhike/basemap.py`, `output.py` | background map, GPX files and the overview page |
| `scripts/build_site.py` | builds the hosted site: the map app and the offline area pages |
| `scripts/export_web_data.py` | writes the map app's static data (`index.json`, one file per loop, GPX) |
| `web/` | the map app on the home page: Vite, TypeScript, React, MapLibre GL |
| `hillhike/tiles.py` | network tiles for the search on the phone (`python -m hillhike tiles`) |
| `core/` | the search in Rust, run in the browser as WebAssembly by `web/src/search/` (`docs/mobile-search.md`) |

How the search works, why it is built this way, and what was tried: `docs/design.md`.

## The hosted site

Render runs `python3 scripts/build_site.py` from `main` and publishes `site/`. That builds the
map app in `web/`, the home page: a big map that finds the nearest loops, with a 3D view of each
loop at its own URL (`/?loop=london-3`). Each area also gets a single-file page that works offline
(`/london/offline.html`); `/london/` and its old `#loop-N` links redirect into the app.
To work on the app: `python3 scripts/export_web_data.py`, then `cd web && npm ci && npm run dev`.
The Mapbox background needs `HILLHIKE_MAPBOX_TOKEN` at build time; without it the map draws its
own relief from open terrain tiles. Site goals, the scorecard and the backlog: `docs/site/`.

### Visitor feedback

Each loop has "Report a problem" and the list has "Request loops near you" (opened up front when
the nearest loop is over 80 km away). Both post to a Cloudflare Worker (`feedback/worker.js`) that
stores them in a D1 database (`feedback/schema.sql`): no accounts, no email addresses, a location
only if the visitor ticks the box, rounded to 0.1°. The Worker's URL is `FEEDBACK_URL` in
`web/vite.config.ts` (or `HILLHIKE_FEEDBACK_URL` at build time); empty hides both forms.
Submissions are reviewed once a day: reports are checked and the loop fixed or removed, area
requests are vetted and go to the owner to approve. Visitors' text is untrusted data.

## Continuing with Claude

`CLAUDE.md` gives Claude the project context: decisions already made, commands, pitfalls and how
to check a change. Claude Code reads it automatically. Elsewhere, ask Claude to read it first.
If Claude runs in a sandbox, it will probably need the four data hosts above allowed, or the
`.osm.pbf` extracts uploaded into `data/`.

## Limitations

1. **No ground check.** Paths come from OpenStreetMap. A path can be closed, private or seasonal
   without being marked so.
2. **Elevation only for the Netherlands and NRW.** Other regions need another WCS provider in
   `dem.py` (`PROVIDERS`). A global model such as Copernicus 30 m is a poor substitute in forests,
   because it measures treetops.
3. **Climbing is smoothed** (25 m window), so totals read somewhat lower than a GPS watch.
4. **Parallel paths** 40–100 m apart are penalised at a lower rate (`score.per_parallel_m`), so
   a loop that passes close to itself on a legitimate crossing pays little. Paths further apart
   are not caught. Scenery uses OSM landuse and natural tags, which are patchy in places, and it
   only exists where a `.osm.pbf` extract is configured (the Overpass fallback has none).
5. **Drive times** come from a route planner without traffic, so they are optimistic.
6. **The GPX download on the published page** is zipped, because the page viewer only allows
   certain file types. Opened from disk, the page offers the plain GPX.
