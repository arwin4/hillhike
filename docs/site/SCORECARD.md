# Too Flat site scorecard

Each improvement round scores the site before and after. A change is kept only if the total goes
up (or stays level while fixing a listed bug) and nothing in "must not break" fails.

## How to measure

```
python3 scripts/build_site.py                    # rebuild site/ from the committed inputs
python3 -m http.server 8000 -d site &            # serve it the way Render does (http, not file://)
node scripts/site_check.js http://localhost:8000/ /tmp/site-check
```

`site_check.js` needs Playwright, and axe-core for the accessibility checks
(`npm i axe-core`, then put its `node_modules` on `NODE_PATH`). It prints the measurements and the
automated score and saves phone (iPhone 13) and desktop (1440 × 900) screenshots of the home page,
the located list, an opened loop and, on a phone, the closed sheet. Chromium needs
`--use-angle=swiftshader` for WebGL without a GPU; the script passes it.

## Points (100, version 3 from 23 Dec 2026)

Version 2 scored 131 of 135 and could no longer rank the work, and it barely looked at the maps.
Version 3 drops the retired area pages and puts a third of the points on how well the map
conveys the hike. Versions 1 and 2 are in the git history.

| Id | What | Points | How |
|---|---|---|---|
| F1 | "Use my location" on screen with nearest loops listed (phone 2, desktop 1); a place search lists the loops nearest that place (2) | 5 | script |
| F2 | After locating, the first card is wholly on screen on a phone | 5 | script |
| F3 | An opened loop is in the URL (2) and a reload opens the same loop (3) | 5 | script |
| F4 | Old links land on the loop (`/london/#loop-3`, 3) and the area (`/london/`, 2) | 5 | script |
| F5 | GPX downloads on phone (4) and desktop (3); on a phone the button is on screen or one short scroll away (3; preview and profile come first, Arwin 23 Dec) | 10 | script |
| F6 | Phone sheet, by touch: dragging the tab down closes (1), a tap on it opens (1), dragging the sheet's text up reaches full height (2); a portrait phone in "desktop site" mode gets the sheet (1) | 5 | script |
| Q1 | No axe WCAG 2 A/AA violations, home and loop, both sizes | 8, minus 3 per rule | script |
| Q2 | Touch targets at least 44 × 44 px on a phone | 4, minus 1 per small target | script |
| Q3 | No JavaScript errors | 4 | script |
| Q4 | No sideways scrolling (2); cards shown within 2 s locally (2) | 4 | script |
| M1 | Every list card shows the loop on a relief preview | 5 | script |
| M2 | The opened loop is wholly on screen and clear of the panel (phone and desktop; squared share) | 5 | script |
| M3 | Walking direction marked along the loop (3) and its start marked (2) | 5 | script |
| M4 | Profile linked to the map: hovering the profile marks that spot on the loop | 5 | script |
| M5 | Steepness shown: the steep stretches stand out on the profile | 5 | script |
| M6 | "Could you picture the walk?" by eye, anchors below | 10 | by eye |
| L | Look: hierarchy (5) and consistency (5), by eye | 10 | by eye |

### M6 anchors (by eye)

1. 0–3: a line on a map.
2. 4–6: the line on shaded terrain, with its start and walking direction.
3. 7–8: also where the climbs are, on the map and on the profile, linked to each other.
4. 9–10: also what the ground is like (woods, open hillside, the few tarmac bits) and a way to
   see the loop in 3D from the ground up.

### Look (by eye)

1. **Hierarchy:** the eye lands on loops and their numbers first; chrome is quiet.
2. **Consistency:** tokens, radii, type and buttons match `BRIEF.md`; no stray default styles.
3. **Clutter (counts against hierarchy):** with every control on screen, could one be merged, moved
   or removed? Count the controls above the first loop on a phone; today that's search, Near me,
   two filters. Anything that adds one must take one away or justify it in `LOG.md`.

The by-eye parts are graded by the same Claude that made the change, so every grade gets a
one-line reason in `LOG.md`. Arwin's comments override them.

## Must not break

1. The offline area page (`/<area>/offline.html`) works as one file, offline and in sandboxed
   viewers (CLAUDE.md): open it with `file://` and check the list, map and download.
2. The Mapbox token is never committed.
3. The font licence is kept with the font (OFL text in `hillhike/static/fonts`).
4. `python -m pytest tests` passes.

## Baseline, 22 December 2026 (main at a07feb4)

Automated 22 of 75, offline 5 of 5, visual 7 of 20: **34 of 100**.

1. T1: the first loop starts at 1,273 px on a phone and 954 px on desktop: the filters, a
   credits paragraph and the sort buttons come first.
2. T2: **no download button on the hosted site.** The page shows "Download GPX" only when opened
   as a file, and the zip button only inside a Claude viewer. On Render (http) neither appears,
   so visitors can only copy the GPX text.
3. A1: one contrast failure on the landing page. A2: 18 small targets (area chips 34 px, buttons
   40 px, Leaflet zoom 30 px, credits button 30 px).
4. Visual 7: hierarchy 1 (list buried), consistency 2 (Leaflet blue "Background" control, two
   separate length sliders), map 2 (pins pile up at the start of nearby loops), landing 2 (plain,
   correct, no sense of the product).
