# Too Flat site backlog

Ranked by expected score gain per hour of work. Each round takes the top item that is not
blocked, does it on a branch, measures it with the scorecard, and logs the result in `LOG.md`.
Re-rank after every round. Items that need Arwin are marked **ask** and are skipped until answered.

## Design pass (round 0, 22 Dec)

1. GPX download that works on the hosted page (T2), as the sun primary button. [T2]
2. Routes first on a phone: compact header, filters folded behind a "Filters" button with an
   active count, credits moved to the info button. [T1, V1]
3. Loop cards after the design artifact: start place as the title, area underneath, three big
   numbers, profile, "Download GPX" and "Directions" in the picked card. [T3, V1, V2]
4. Map controls in the site's style (zoom, background picker, credits) at 44 px. [A2, V2]
5. One length control with two handles instead of two sliders. [V2]
6. Landing page with a short pitch, the area card showing the loop count and range. [V4]

## Next rounds

1. Selected loop in the URL (`#loop-3`) so a loop can be shared and the back button works.
2. Start-point marker distinct from the pins; spread overlapping pins at low zoom.
3. Elevation profile with distance and height axis labels, and a hover/tap readout linked to a
   marker on the map.
4. "Near me": sort by straight-line distance from the visitor, asked only on tap, never stored.
5. Clean start names in the pipeline itself ("parking near X (parking)" → "X car park").
6. Print stylesheet: map, profile and stats for one loop on one A4 page.
7. Dark map-friendly focus styles and a skip link to the list.
8. Page weight: the London page is 6.4 MB because the basemap images are inlined. Lazy-decode
   them, or serve them beside the page on Render while keeping the single-file build. [R3]
9. Installable PWA (manifest, icon, offline cache of the page). **ask** (plan decision 1)
10. Rebuild Arnhem on the site (needs the "Build Arnhem loops" workflow output committed).
