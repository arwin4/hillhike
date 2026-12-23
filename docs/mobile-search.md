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

## Network tiles and the app (built)

1. `python -m hillhike tiles --config london.yaml` (workflow "Build network tiles") cuts the
   region's paths into 0.05° × 0.08° gzip tiles (`hillhike/tiles.py`, format in its docstring)
   with surface class, scenery share and a 10 m elevation profile baked in, into
   `site/tiles/<name>/`. Elevation for London: terrain tiles at zoom 13 (as close to the EA data
   as zoom 15 on the nine London loops). The Netherlands and Germany need laser data instead.
2. `core/src/tiles.rs` joins the tiles around a point by OSM node id, samples every 5 m, keeps
   the 2-edge-connected core and starts on the nearest junction with an unpaved path (within
   400 m), which gives more loops under the tarmac cap than the nearest junction.
3. `web/src/search/` runs the search in up to three Web Workers, one loop per seed (1, 2,
   3, ...). A recipe (point, length range, seed, settings version, data version) gives the
   same loop in any browser and from `core`'s command line (pure-Rust maths via `libm`), so
   a share link holds the recipe, not the route, and a server could check a submitted loop by
   running it again.
4. Settings for the phone (`PARAMS` in `web/src/search/index.ts`): `paved_penalty=8000`
   (Python uses 2000) and `repair_iters=40`, a second improvement pass for loops that break
   only the tarmac cap. On ten Box Hill start points, 12 seeds each, 15–30 km: 18 loops and 6
   start points with a loop, against 10 loops and 4 with Python's settings.
5. Timing in emulated phone Chrome (Pixel 7 profile, cloud CPU, three workers): first
   5–10 km loop after 0.45 s, first 20–30 km loop after about 4 s. Reproduce a loop:
   `core/target/release/hillhike-core --tiles site/tiles/london LAT LON paved_penalty=8000,repair_iters=40,min_km=5,max_km=10 seed=N trials=1`.

## Next steps

1. Rebuild `core/` with `core/build-wasm.sh` after changing it (the `.wasm` is committed, the
   site host has no Rust).
2. Laser elevation (the shared elevation store) for the Netherlands and Germany tiles.
3. Move the city builds in CI to the Rust search (`search.engine: rust`, done for the code; the
   city profiles switch over in their own thread). Measured on 23 Dec, London, 5–30 km, three
   areas (Box Hill, Leith Hill, St Martha), 10 starts each, three seed sets, 4 cores:

   | | Search time (3 areas) | Feasible loops | Best score (mean) | Top-5 mean |
   |---|---|---|---|---|
   | Python, 10 trials per start | 167 s | 260 | 654 | 570 |
   | Rust, 10 trials | 29 s | 265 | 628 | 547 |
   | Rust, 20 trials | about 60 s | 532 | 689 | 607 |

   Rust's own scores equal Python's re-measured ones to 0.1. At equal trials the two are within
   seed noise (Rust lower on Box Hill, higher on St Martha); at 20 trials Rust matches Python
   on Box Hill and beats it on Leith Hill and St Martha, still about 2.8× faster.
4. "Add this loop for others": the phone sends a recipe, a nightly job reruns it.

## Towns with few good starts (23 Dec)

A searched place is an area: the search starts from up to 8 car parks, stations and the
nearest path junction within 3 km, and fills any slots left from up to 6 km (Henley had 3
within 3 km: 0 loops before, 4/6/3 of 24 tries at 5–10/10–20/20–30 km after). Sevenoaks still
finds almost none: within 5 km its unpaved paths are 134 pieces, the largest 24 km, joined by
lanes (Dorking: largest 104 km), so nearly every loop breaks the 10% tarmac rule. That is the
map plus the rule, not the search.

## Share links that survive updates

A ?loop= link holds the recipe and, after a `~`, a compact copy of the route
(web/src/search/share.ts: simplified to 4 m across and 1.5 m in height, about 1.1 KB for 15 km,
1.5 KB for 20 km). loopFromShareId rebuilds from the recipe while the search settings and the
tile data are unchanged; after an update it draws the copy instead. The copy comes from the
link, so it is checked (format, size, plausible walk: steps under 2 km, 1–60 km, closed),
its length and climbing are measured here (about 5% under the search's figure, which smooths
first), it is marked `fromLink`, and it is never published as one of ours: only a recipe is
rerun for "Add this loop for others".

## Exact start point (option)

findLoops({..., exact: true}) starts every loop at the chosen point itself, snapped to the
nearest path (startKind "point"). If its first 12 seeds give no loop, it goes on by itself with
the starts near the point (progress.fellBack), whose startKm is the distance from the point.
An exact recipe ends in `_e`; links without it are area searches as before.
London, 12 tries at 5–10 / 10–20 / 20–30 km, exact: Box Hill 10/7/5, Leith Hill 11/5/8,
Dorking centre 8/5/5, Henley and Sevenoaks 0 (so they fall back).

## Look-alike loops (23 Dec)

findLoops drops a loop when more than 40% (SIMILAR) of the shorter one runs on or within about
40 m of the other's paths, keeping the better score; a better look-alike is sent with
`replaces` so the screen can swap it in. Only different loops count towards `want`, so the
search keeps trying. Ashdown Forest, 10-20 km, 49 tries: 9 loops, 4 replaced by better twins,
1 dropped, 5 different ones shown. Steering later tries towards new directions (golden-angle
headings per start) was tried and dropped: over 4 places x 2 lengths x 48 tries it gave fewer
loops (89 vs 111) and fewer different ones (35 vs 41). The builds keep their own stricter rule
(select.py: 25% of shared 50 m cells).

## Arnhem region (23 Dec, built in the sandbox)

`python -m hillhike tiles --config config.yaml`: Gelderland + Regierungsbezirk Düsseldorf
extracts (uploaded; Geofabrik is unreachable from the sandbox, so they go in cache/pbf under
their region names), elevation from the store (AHN, NRW). 118 tiles, 7.8 MB, about 55 minutes
the first time (store downloads), 2.5 minutes after. Utrecht and Limburg are missing, so
index.json lists `offer`: the 69 tiles whose neighbours within one tile all have paths; the
phone offers loops only there. 24 tries at 5–10 / 10–20 / 20–30 km: Posbank 18/13/8,
Nijmegen hills 8/14/9, Reichswald 10/7/6, Wageningen 6/2/2, Arnhem centre 4/5/4; Amerongen
(Utrecht border) is not offered.

## Surface strip (23 Dec)

Each edge's flag byte also carries the class that `surface.kind` gives its way (paved, gravel
or earth, and whether it is tagged or guessed), so a loop made on the phone gets the same
`surface` runs as a published loop file: `[from_m, class, source]`, runs under 40 m joined to
their neighbour, as in `surface.runs_for`. On two Arnhem loops the Rust runs matched
`surface.annotate` on the same line to within 0.3% of the length per class. Tiles built before
this have no strip bits, and their loops come without `surface`: London until its tiles are
rebuilt (it needs CI, as most of its extracts aren't in the sandbox).

## More regions (23 Dec)

Tile profiles `tiles-<name>.yaml` (Rhine-Ruhr, Birmingham, Paris, New York) are built by the
"Build network tiles" workflow, which reads each profile's cache folder, so several can run at
once. Elevation is Mapterhorn at zoom 13 (a Box Hill loop: 375 m, against 377 m at full
resolution and 358 m from terrarium); London moved to it too. Arnhem stays on `store`:
Mapterhorn there is GLO-30, 6% high in the Veluwe woods.

Loops from 12 tries per length band (5-12, 12-20, 20-30 km): Siebengebirge 6/1/1, Harriman
5/6/5, Bear Mountain 2/4/5, Church Stretton 6/4/4 (of 24), Box Hill 5/5/5. Thin where the paths
are mostly tarmac under the 10% rule: Ruhr valley at Essen 0, Hohensyburg 2/1/0, Malverns 3/1/0
(of 24), Clent 0.

Paris (built with terrain tiles filling Mapterhorn gaps, as the IGN WMS failed): Fontainebleau
10/11/12, Chevreuse 4/1/1, Montmorency 2/0/0, central Paris 0.

Made loops that are look-alikes (40% rule) of a published loop near the place are dropped and
don't count toward the set (`progress.published`), as the published one is on the map already.

North America and Brussels (23 Dec), loops per 12 tries at 5-12/12-20/20-30 km: Blue Hills
7/6/3, Great Falls 5/2/0, Sugarloaf 0/2/0, Catoctin 1/3/0, Bromont 4/4/3, Sutton 2/4/4, Mont
Saint-Bruno 1/0/0, Mount Royal 0. Philadelphia gives none at Wissahickon, Valley Forge or the
Delaware Water Gap (length and tarmac rejects). These regions use terrain tiles, not the national WCS, to
fill Mapterhorn gaps, so a slow elevation service can't hang a build.
