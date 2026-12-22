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
automated score and saves phone (iPhone 13) and desktop (1440 × 900) screenshots of the landing page,
the list, a picked loop and the download.

## Points (135, version 2 from 22 Dec 2026)

Version 1 had 100 points for the loop pages. Version 2 adds 35 for the map app on the home page
(H1 to H6), after the automated part of version 1 reached its maximum.

| Id | What | Points | How |
|---|---|---|---|
| T1 | First loop visible without scrolling | 10 phone, 5 desktop | script |
| T2 | GPX download works on the hosted page | 8 phone, 7 desktop | script (a real download event) |
| T3 | Download button on screen right after picking a loop on a phone | 10 | script |
| A1 | No axe WCAG 2 A/AA violations (landing, list, picked) | 10, minus 3 per rule broken | script |
| A2 | Touch targets at least 44 × 44 px on a phone | 10, minus 1 per small target | script |
| R1 | No JavaScript errors | 5 | script |
| R2 | No sideways scrolling on a phone | 5 | script |
| R3 | Page loads in under 1.5 s locally | 5 (2 under 3 s) | script |
| R4 | Works opened as a file, offline (map, list, download) | 5 | by hand: open `site/london/index.html` with `file://` |
| V | Visual quality, judged from the screenshots | 20 | by eye, rubric below |
| H1 | App: "Use my location" on screen, nearest loops listed | 5 phone, 2 desktop | script |
| H2 | App: an opened loop is in the URL (shareable) | 3 | script |
| H3 | App: GPX downloads; on a phone the button is on screen | 4 phone, 3 desktop, 3 | script |
| H4 | App: no axe violations | 5, minus 2 per rule | script |
| H5 | App: touch targets on a phone | 5, minus 1 per small target | script |
| H6 | App: no JavaScript errors | 5 | script |

### Visual rubric (0–5 each, sum of four × 1)

1. **Hierarchy:** the eye lands on loops and their numbers first; chrome is quiet.
2. **Consistency:** tokens, radii, type sizes and button styles match `BRIEF.md` and the design
   artifact; no stray default styles (Leaflet blue links, browser chips).
3. **Map:** routes stand out from the background; controls look like part of the site; pins
   don't hide each other at the default zoom.
4. **Home page:** says what the site is in one glance and leads straight to a loop.

The visual score is self-graded by the same Claude that made the change, so it counts for only
a fifth of the total and every grade gets a one-line reason in `LOG.md`. Arwin's comments
override it.

## Must not break

1. The page works as one file, offline and in sandboxed viewers (CLAUDE.md).
2. The Mapbox token is never committed.
3. The font licence is kept with the font (OFL text in `hillhike/static/fonts`).
4. Pin numbers match list numbers whatever the sort order.
5. `python -m pytest tests` passes.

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
