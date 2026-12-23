# CLAUDE.md

Guidance for Claude (Claude Code, or Claude with a code workspace) working on this repository.
Read `README.md` for usage and settings, and `docs/design.md` before changing the search or scoring.

## What this project is

A generator of hilly loop hikes (5–30 km by default) around Arnhem, the Netherlands, and other cities (one profile per city, see below): OSM paths
plus AHN/NRW elevation in, GPX files and an offline overview page (`out/index.html`) out. Most
changes people ask for are configuration (`config.yaml`), not code: other lengths, new areas,
paving limits, drive limits, list size. Prefer a config change when one does the job.

## Decisions already made with the original owner (keep unless the user says otherwise)

1. Loops only, never out-and-back; no section walked twice in either direction (crossings are fine).
2. No zigzagging up and down the same hill, and no long stretches alongside an earlier part of
   the loop. Both are penalised in the score, not forbidden.
3. Paved share at most 10% (a hard rule; the owner tightened it from 20%).
4. Start points: free car parks and train stations from OSM.
5. Germany is fine; what matters is drive time from Arnhem (45 min default, 60 for the western
   Heuvelrug and northern Veluwe, none for north and central Limburg).
6. South Limburg is deliberately excluded.
7. The list must be varied (cap per area, length bands, little overlap), not ten versions of the
   best hotspot.
8. A long loop shape is fine; there is no roundness requirement.
9. Loops are 5–30 km (Arwin, Dec 2026; was 15–30). Each area should offer a mix of lengths:
   `selection.length_classes` ranks short, medium and long loops apart and gives each a share
   of the search trials, so short loops are neither crowded out nor crowding out long ones.
10. New cities are chosen by expected users (people within reach × how much they hike × how
   hidden the good hills are), worldwide. Profiles: `london.yaml`, `cologne.yaml`, `ruhr.yaml`,
   `birmingham.yaml`, `randstad.yaml`, `paris.yaml`, `newyork.yaml`, `toronto.yaml`; they run in
   the cloud through the "Build city loops" workflow (`cities.json` lists which a push builds).
   Areas are found with the worldwide Terrain Tiles; climbing always comes from bare-earth data.

## Commands

```
python -m pip install -r requirements.txt
python -m hillhike fetch                 # OSM extracts, once (~600 MB)
python -m hillhike run --only Posbank    # one area: the fastest way to test a change
python -m hillhike run                   # all areas
python -m hillhike score route.gpx       # rate any GPX with the current metrics
python -m pytest tests                   # metric checks, under a second
```

## Things that will trip you up

1. **Runs are long.** The first run takes about 1.5 hours (elevation downloads plus about 5 minutes
   of search per area). Test with `--only <area>` first. In a sandbox that stops background jobs
   when your reply ends, run in the foreground in chunks, or keep the turn going until the job
   has finished.
2. **The cache is keyed by settings** (`cli.py`: `area_key`, `net_path`, `search_fp`). A config
   change rebuilds only what it affects. If you add a setting that changes results, add it to the
   matching fingerprint, or stale results will be reused silently.
3. **Network.** Needed hosts: `download.geofabrik.de`, `service.pdok.nl`, `www.wcs.nrw.de`,
   `router.project-osrm.org`. Sandboxed environments often block them. If they're blocked, ask the
   user to allow them, or to upload the `.osm.pbf` extracts into `data/` with the names in
   `config.yaml`. Don't hammer the public Overpass API (`osm.py` fallback); its operators ask
   automated tools to use extracts.
4. **Score units.** `selection.min_score` is in score units (climbing minus 18 m per km minus
   penalties). It must be revisited when `score.per_km` or the length range changes a lot.
5. **The paved cap is applied before picking** (`cli.export`), so a failing loop cannot block a
   passing one from the same area. Keep it that way.
6. **The overview page** must work offline and inside sandboxed viewers that block outside tiles
   and downloads. That's why it bundles Leaflet and draws its own background (AHN hillshade + OSM
   land cover and paths, `basemap.py`). It offers the GPX as a zip when downloads must go through
   a viewer's save prompt. Don't reintroduce online tile layers as the default.
7. **Elevation** for scoring comes from bare-earth national data: AHN (NL), NRW, EA / OS
   Terrain 50 (GB), IGN RGE ALTI (France), USGS 3DEP (US), NRCan HRDEM (Canada); see
   `dem.PROVIDERS` (USGS via the 1/3" COG tiles, `usgs13`; the 1 m image service times out). Global models like Copernicus 30 m or the Terrain Tiles measure treetops and
   are badly wrong in forests; the Terrain Tiles are only used to *find* hilly areas. An area
   whose elevation service fails mid-run is skipped (not cached), not filled flat.

## How to check a change

1. `python -m pytest tests`.
2. `python -m hillhike score` on a known good route. The reference was a 27.6 km Nijmegen loop
   with about 740 m of climbing (27 m/km), no revisits and one repeated summit.
3. `run --only` on one strong area (Posbank or Nijmegen hills). Compare the best scores printed
   before and after, from the same start points: the seeds are fixed per start.
4. Open `out/index.html` and look at the shapes. Spurs, parallel legs and zigzags show up
   immediately.

## Status and next steps (as of December 2026)

1. Done: the 15–30 km list for the Arnhem region (25 loops, at most 10% paved), the offline
   overview page, and a speed-up of the search (about 2.2× faster, identical results from the
   same seeds: vectorised tree sums, cached corridor lookups, a bounded Dijkstra with a fallback).
2. Done: the **precomputed catalogue** (`catalogue.yaml`): 159 loops, 10–50 km, up to 30% paved,
   no drive times, filtered on the page by length, paved share, climbing and area. Drive times
   are deliberately left out for now.
3. Done: London (UK pilot). In progress (Dec 2026): more cities ranked by expected users, see
   decision 10. Melbourne is next once Geoscience Australia's WCS returns heights (`ga5m`).
4. An on-demand hosted search (and possibly a Rust/C++ core) only once the catalogue shows
   demand.

## The site

The hosted site is built by `scripts/build_site.py` on Render. Its home page is the map app in
`web/` (Vite, TypeScript, React, MapLibre GL), which reads static JSON from
`scripts/export_web_data.py`; a picked loop is a URL on the big map (`/?loop=london-3`). The
per-area pages from `output.py` remain as one offline-capable file each (`/<area>/offline.html`);
`/<area>/` and its old `#loop-N` links redirect into the app.
Agreed with the owner (Dec 2026): the search stays in Python; the app is for finding hikes only,
not guiding them; an installable web app first, Capacitor for the stores later. Read
`docs/site/BRIEF.md` before site work and measure changes with `scripts/site_check.js`.

## Style

Python 3.10+, numpy/scipy, no frameworks. Keep modules small and flat as they are. Comments say
why, not what. Settings live in `config.yaml` with a one-line comment each, and new ones get a
line in the README's configuration section.
