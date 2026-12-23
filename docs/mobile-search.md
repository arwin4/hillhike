# Loop search on the phone (Rust/WebAssembly)

Status, December 2026: a working experiment, not yet in the app. The goal is coverage:
a visitor gets hilly loops from their own start point, not only from the areas we
precomputed.

## What exists

1. `core/`: the search ported to Rust: construction through high junctions, the three
   improvement moves (detour, reroute, GRASP), the score and all metrics (climbing,
   alongside, parallel path, repeated summit, scenery), the hard rules. It builds natively
   (`cargo build --release`, a command-line benchmark) and as WebAssembly
   (`cargo build --release --lib --target wasm32-unknown-unknown`, 180 KB, no
   dependencies, no bindgen).
2. `core/www/`: a Web Worker that runs the search and a test page (`bench.html`).
3. `python -m hillhike graph --config X [--only AREA]`: writes an area's network
   (`hillhike/graphbin.py`, format in its docstring) for the Rust search.
4. `dem.py` provider `terrarium`: the open worldwide terrain tiles that the web map already
   draws its relief from.
5. `scripts/compare_dem.py` and the "Compare elevation sources" workflow: terrain tiles
   against AHN, NRW and EA on forest squares.

## Measurements (Box Hill, 10 start points, 10 loops each, 80 moves per loop)

| | Python | Rust native | Rust in Chrome (WebAssembly) |
|---|---|---|---|
| time per start point, one core | 18–19 s | 3.1–3.6 s | 4.2 s; 22 s at 4× CPU throttling |
| feasible loops | 3.7% of trials | 4.8% of trials | same code as native |
| best loop per run (score) | 375, 597, 578 | 438, 503, 585, 646, 487 | |

The Rust search follows the same rules and settings; it uses its own random numbers, so
loops differ seed for seed but are of the same quality. A 4× throttled cloud core is a rough
stand-in for a mid-range phone, so expect about 10–20 s per start point on a phone, and a
phone's several cores can search several start points at once.

Elevation: on the nine London pilot loops, terrain tiles at zoom 15 gave climbing within
+5% of the EA laser data on average (−3% to +10% per loop). In the Netherlands and Germany
they are not good enough (`compare_dem.py`, climbing along ten 2 km transects per square):

| square | reference | bias | climbing, reference | climbing, tiles |
|---|---|---|---|---|
| Posbank (forest) | AHN | +3.4 m | 709 m | 432 m (−39%) |
| Hoog Soeren (forest) | AHN | +4.9 m | 381 m | 392 m (+3%) |
| Amerongen (forest) | AHN | +2.2 m | 204 m | 259 m (+27%) |
| Nijmegen hills | AHN | +3.7 m | 313 m | 211 m (−33%) |
| Reichswald (forest) | NRW | +7.7 m | 320 m | 269 m (−16%) |

So there the elevation must come from AHN/NRW, baked into the network data beforehand;
the phone cannot simply fetch terrain tiles.

## The limit is data, not speed

The search needs the walkable network with surface classes and an elevation profile per
path. Options for places we haven't precomputed:

1. **Our own network tiles (recommended).** Run the existing Python pipeline (OSM extracts,
   `graph.classify` with the UK rights-of-way rule, scenery, best elevation per country)
   over whole regions in CI and publish compact network tiles as static files. A compact
   encoding (1 m coordinates, elevation every 10 m in 0.1 m steps, all delta-coded) is
   about 1.0 MB gzipped for the 22 × 22 km Box Hill area, so roughly 2 KB per km²:
   England about 280 MB in total, a search downloads about 1 MB. No search runs in CI, so
   this is far cheaper than precomputing loops.
2. Overpass on demand: rate-limited, and its operators ask automated tools not to. No.
3. Vector map tiles (OpenMapTiles schema has `surface`): geometry is clipped and
   simplified per tile and junctions must be guessed; Mapbox's terms also limit reuse of
   its tile data. Fallback only.

Elevation for those tiles: national laser data where we have a provider (AHN, NRW, EA).
Terrain tiles are fine for England but not for the Netherlands or Germany (see above), so
check a country with `compare_dem.py` before relying on them there.

## Next steps

1. Compact `.hhg` v2 encoding and tiling (a fixed grid, the phone loads the tiles around the
   start point and stitches them).
2. A CI job that builds network tiles for one region (England south-east or Gelderland).
3. In `web/`: "Find loops from here" on the map: pick a point, load tiles, run the worker,
   stream loops onto the map as they are found.
4. Stream results per trial instead of per start point, so the first loop shows in seconds.
