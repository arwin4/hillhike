# Too Flat site improvement log

One entry per round: date, what changed, score before → after, and why it was kept or dropped.

## 22 Dec 2026, round 0: brief, scorecard, baseline

Baseline 34 of 100 (see SCORECARD.md). Biggest finding: the hosted page has no working GPX
download.

## 22 Dec 2026, round 0: design pass, part 1 (layout and download)

Score 34 → 91 (automated 22 → 75, offline 5 → 5, visual 7 → 11). Kept.

1. Download GPX now works on the hosted page (a blob link; the zip route stays for Claude
   viewers). It is the sun primary button in the picked card.
2. Routes first: the first card starts at 501 px on a phone (was 1,273). Filters fold behind a
   button with an active count; the background explanation and credits moved to "About this map".
3. Cards after the design artifact: start place as the title, area and start kind below, four
   numbers, a profile with axis labels when picked. Sort is one menu.
4. One length control with two handles; all touch targets 44 px; map controls restyled.
5. Landing page: pitch, facts, area card with the loop count, range and best climb.

Visual grades: hierarchy 4 (loops first, numbers large), consistency 3 (tokens followed; landing
and list still feel like two sites), map 2 (pins pile up, no sense of the terrain from the list),
landing 2 (no map, which Arwin asked for). Screenshots: `shots/r0-*.jpg` (before left, after right).

The automated checks are now near their maximum, so the next rounds need harder measures:
Arwin's 22 Dec feedback (playful modern look, great maps, a big map homepage asking "let's find a
hilly hike near you") becomes scorecard v2.

## 22 Dec 2026, round 1: design pass 2 (map app, new look)

Score (version 2, of 135): 131. Loop pages: automated 75 of 75, offline 5 of 5. Map app: 35 of
35. Visual 16 of 20. Kept.

1. Home page is now the map app (`web/`: Vite, TypeScript, React, MapLibre GL, as agreed with
   Arwin): a full-screen relief map, "Let's find a hilly hike near you", location on tap (never
   stored), nearest loops listed, and each loop opened in a tilted 3D terrain view with its
   profile, GPX download, directions and a share link (`?loop=london-3`).
2. Data: `scripts/export_web_data.py` writes the index (40 KB), one file per loop and the GPX.
3. Look: warm paper ground, sun tags for climbing, ink-outlined pills, Bricolage Grotesque
   (OFL, replacing Klima, which was CC BY-NC-ND). Loop pages got the same palette and font, a
   relief-map preview on each card, and `#loop-N` links.
4. Without the Mapbox token the app draws its own colour relief and hillshade from the open
   Terrarium tiles; with it (on Render) Mapbox outdoors sits under the hillshade.
5. Clean-up: removed the Klima files and the unused font candidates, ignored build output,
   updated README, CLAUDE.md, the brief and this scorecard.

Visual grades: hierarchy 4, consistency 4 (app and loop pages now share palette and type; the
loop pages' Leaflet map still looks older), map 4 (3D terrain reads as hills; no place names
without the token), home page 4 (the ask is clear; the list below it is plain text cards).
