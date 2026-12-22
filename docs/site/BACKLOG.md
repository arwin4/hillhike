# Too Flat site backlog

Ranked by expected value per hour of work. Each round takes the top item that is not blocked,
does it on a branch, measures it with the scorecard, and logs the result in `LOG.md`. Re-rank
after every round. Items that need Arwin are marked **ask** and are skipped until answered.

## Done

1. Design pass 1 (22 Dec): working GPX download on the hosted page, routes first on phones.
2. Design pass 2 (22 Dec): the map app as home page, warm palette, Bricolage Grotesque, map
   previews on the loop pages, links to single loops.

## Next rounds

1. Loop detail in the app gets the map preview treatment on the list cards: a small relief map
   of each loop's shape, so the list itself shows what the hikes look like.
2. Elevation profile linked to the map: hovering or dragging along the profile moves a marker
   along the loop in the 3D view.
3. A slow fly-along of the loop in 3D (one tap, stops on touch; off with reduced motion).
4. Filters in the app (length, climbing, paved) as chips above the list.
5. Clean start names in the pipeline itself ("parking near X (parking)" → "X car park").
6. Installable web app: manifest, icons, offline cache of the index and opened loops.
7. Spread overlapping start pins at low zoom on the loop pages, or retire those pages' own map
   in favour of a link into the app.
8. Print stylesheet for one loop on one A4 page.
9. Page weight of the loop pages (6.4 MB from the inlined basemap images).
10. Rebuild Arnhem on the site (needs the "Build Arnhem loops" workflow output committed).
11. Two looks side by side (for example Fraunces with Instrument Sans as a calmer, editorial
    alternative), switchable, but only if both are vetted and both look great.
12. Last: explore a Rust search core with spare budget. Tell the coordinator instead of starting
    it; it gets its own thread.
