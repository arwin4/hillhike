# Design notes

How hillhike finds loops, why it is built this way, and what was tried along the way.

## The problem

Find closed walking loops of a given length range that maximise climbing, subject to: no section
walked twice, little paving, no zigzagging up and down the same hill, and a varied final list. In
research terms this is a variant of the arc orienteering problem, which is NP-hard, so the tool
uses heuristics rather than an exact solver. Standard route planners (GraphHopper, BRouter,
OSRM) cannot do it directly: they minimise a positive cost, and climbing cannot be a negative
cost. They are fine for routing between waypoints, which is what the tool does internally with
SciPy's Dijkstra.

## Pipeline per area

1. **Path network** (`graph.py`). Walkable OSM ways are split at junctions. Each piece gets a
   surface class (paved or unpaved, from `surface`, `tracktype` and `highway`) and an elevation
   profile sampled every 5 m. The network is reduced to its largest *2-edge-connected* core:
   nodes from which you can leave and return without walking an edge twice. Starts and waypoints
   are only taken from that core. Without this, a waypoint on a dead-end spur forces an
   out-and-back.
2. **Start points** (`cli.py`). Free car parks and railway stations from OSM, ranked by the relief
   within 1.5 km, at least 1.2 km apart, within the drive limit.
3. **Construction** (`search.py`, `construct`). A random circle through the start; 3–5 waypoints on
   it, each snapped to one of the highest nearby junctions; legs routed in sequence. The routing
   cost per metre is the surface factor divided by a bonus for relief (climb plus descent, since
   a loop descends as much as it climbs), and is cut by `search.scenery_discount` for the share
   of an edge inside woods, heath, water or nature reserves. Edges already used are made 200× more
   expensive, a soft ban, so a leg never fails outright. Edges next to the loop so far cost 4× more.
4. **Improvement** (`improve`). Repeatedly cut a random stretch of 0.6–3.5 km and rebuild it,
   keeping the change only if the score improves. Three kinds of rebuild:
   1. a detour through a high junction to one side,
   2. a direct reroute,
   3. the GRASP detour described below.
5. **Score** (`route.py`): climbing − 18 m per km − 0.5 per metre alongside an earlier part of
   the loop − 0.15 per metre running 40–100 m beside one − 40 per repeated summit + 5 m per km
   through scenery, with soft penalties for breaking the hard rules during the search. A loop is
   listed only if it meets the hard rules exactly.
6. **Selection** (`select.py`): greedy by score, with a cap per area, one loop per area per length
   band, and at most 25% overlap with any loop already picked.

## How the metrics work

1. **Climbing**: the profile is smoothed over 25 m, then counted with 1 m hysteresis. Measured on
   two routes, the difference between 5 m, 1 m and 0.5 m elevation data was under 1%, so 5 m
   tiles are used to keep downloads small.
2. **Alongside** ("revisit"): metres of the loop within 40 m of a point more than 1 km earlier
   along the loop, counting only runs longer than 150 m, so plain crossings are free.
3. **Repeated summit**: climbs of at least 8 m whose top lies within 150 m of an earlier climb's
   top.
4. **Parallel path**: the same test as "alongside" with an outer radius of 100 m, leaving out what is
   already within 40 m. This catches a return leg on a path next to the outbound one, which a plain
   crossing does not do. On the nine London pilot loops it flags five, at 150–500 m each.
5. **Scenery**: the share of each edge's 5 m samples inside OSM woods (`landuse=forest`,
   `natural=wood`), heath, water, or `leisure=nature_reserve`, from the same extracts as the
   paths. Scenic km is that share times length. Where a city's hills are open farmland, this term
   is near zero, so it only ranks loops; it cannot make a poor loop feasible.

## Calibration

The reference was a hand-picked 27.6 km loop around Nijmegen with about 740 m of climbing
(27 m/km), essentially no revisits and one repeated summit. The scoring rates it well, and the
best generated loops reach a similar 25–28 m/km.

## The GRASP detour (from LeConte 2016)

Source: LeConte's 2016 master's thesis on the *Quality Arc Orienteering Problem*, for scenic
cycling routes. Its rebuild step:

1. Grows shortest-path trees from both ends of the gap.
2. Treats every arc where the two trees meet as a complete candidate route.
3. Keeps the above-average candidates (a "restricted candidate list") and picks one at random.

Here the candidate quality is estimated as summed climbing − `per_km` × km − 0.3 × paved metres.
The thesis's scores are fixed per arc, while climbing only adds up properly over a smoothed
profile, so this is an estimate. The best three candidates are re-checked with the full metrics.

Test result: the same 8 start points per area, on Nijmegen and Posbank. The GRASP variant took
about 40% longer. The average best loop was equal at Posbank and worse at Nijmegen, but it found
the single best loop at Posbank (29.7 km, 793 m). Used as an extra search pass on the seven
strongest areas, it improved the best listed loop in six of them. That pass also benefited from
searching with the 10% paved cap built in, though. It is kept for half of the improvement moves
(`search.grasp_prob`).

## Speed

Profiling one start point at Posbank showed the time went to Python loops around the compiled
parts, not to route-finding itself. Three changes made the search about 2.2× faster with
identical results from the same seeds:

1. Distance and climbing along the GRASP search trees are summed by pointer doubling in numpy,
   instead of a Python loop over every node.
2. The edges near each edge (for the "alongside the loop so far" cost) are cached per start point.
3. Each leg's Dijkstra first searches only up to a generous cost bound, with a fallback to the
   whole network. Distances within the bound are exact, so results don't change.

What remains is mostly SciPy's Dijkstra and the per-move metrics. A compiled core (Rust or
C++) would help further, but is only worth it for on-demand search.

## Things tried and dropped

1. **Overpass API for map data**: the public server was at capacity and asks automated tools to
   use extracts. Geofabrik extracts plus pyosmium are faster and work offline.
2. **Rewarding only uphill in routing**: rewarding relief in both directions found clearly more
   climbing.
3. **Hard bans on reused edges**: legs failed to find a way back to the start; the soft ban plus
   a final check works better.
4. **Online map tiles on the overview page**: blocked in the artifact viewer, and OSM's tile
   servers refuse pages opened from disk. Hence the self-made background map: AHN hillshade, OSM
   land cover and paths.

## Ideas not done

1. A **curviness** term, and scenery from viewpoints or distance to busy roads (scenery so far is
   woods, heath and water only).
2. ~~**Catching parallel paths 40–100 m apart**~~ (done, see "Parallel path" above).
3. ~~**Automatic hotspot discovery**~~ (done, `hillhike/scan.py`): relief on a 250 m grid of OS
   Terrain 50, peaks picked greedily, kept if a railway station is within 8 km and the peak is
   within 65 km of home. On London it finds four of the five hand-picked areas; Chequers is
   missed (2 km relief 78 m, below the 90 m threshold) and its Buckinghamshire extract is not
   in the project files, so its stations are unseen. Terrain 50 is used for detection because it
   needs no rate-limited service; the search itself still uses the EA 2 m data.
4. ~~**Reusing the full GRASP construction** for the first loop, not just for rebuilds~~ (tried,
   see "GRASP for the first loop" below; kept off).

## GRASP for the first loop (tried, kept off)

`search.grasp_construct` builds each loop's legs with the GRASP detour instead of the single
shortest path (`chain`, `grasp=True`). It is off by default, and left out of the cache fingerprint
while off. The benchmark is `scripts/bench_grasp.py`: the same London reference areas, start
points and seeds for both settings, with OS Terrain 50 for elevation (Box Hill, Leith Hill and
Westerham; 10 starts each, 2 seeds, 10 loops per start).

| area | setting | best | mean of starts' best | feasible loops | search time |
|---|---|---|---|---|---|
| Box Hill | off | 722 | 429 | 11 | 554 s |
| Box Hill | on | 334 | 246 | 4 | 621 s |
| Leith Hill | off | 434 | 333 | 3 | 420 s |
| Leith Hill | on | 376 | 356 | 6 | 463 s |
| Westerham | off | none | none | 0 | 419 s |
| Westerham | on | 111 | 111 | 1 | 499 s |

Feasible loops are rare (about one in twenty loops built), so each cell rests on a handful of
loops. The GRASP setting found fewer feasible loops overall (11 against 14), its best loop was
lower in two of three areas, and it took about 14% longer. The one mean that rose (Leith Hill) is
six loops against three. There was no clear gain, so it stays off. Revisit it with more starts,
or when the scores are checked on the EA 2 m elevation rather than OS Terrain 50.
