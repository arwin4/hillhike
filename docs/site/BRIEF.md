# Too Flat site brief

The guide for every change to the hosted pages (`site/`, built by `scripts/build_site.py` from
`hillhike/output.py`). Read it before a site change; the scorecard and backlog sit beside it.

## Who it is for

1. A walker in or near London (and later Arnhem) who wants a properly hilly day hike and can't
   find one by hand. Usually on a phone, often the evening before or at the trailhead.
2. Arwin, the owner, who mostly checks the site on a phone and often has no computer at hand.

## The jobs, in order of importance

1. Find a loop that fits: length, climbing, how far away it starts.
2. Judge it quickly: shape on the map, elevation profile, paved share, where it starts.
3. Take it along: download the GPX (or copy it), and get directions to the start.

## Principles

1. **Phone first.** Every screen is designed at 390 × 844 first, then widened.
2. **Routes before chrome.** The first route is visible without scrolling on a phone.
   Explanations, credits and filters fold away until asked for.
3. **The map and the list are one thing.** Tapping either selects the same loop in both.
4. **Numbers are the content.** Length, climbing and paved share are large, aligned and
   tabular; labels are small.
5. **Ink and sun.** Ground #F7F8FA, white surfaces, ink #1E2B22, sun #E9A23B for fills and the
   one primary action per screen, sun ink #A65F12 for text accents. Klima for all type, embedded
   unmodified (CC BY-NC-ND 4.0: no subsetting, credit kept). Cards 10 px radius, buttons and
   chips 20 px. Flat: hairlines and at most a 1–2 px shadow.
6. **Works anywhere.** One self-contained file per area; it must work offline and in sandboxed
   viewers (CLAUDE.md, "The overview page"). Online tiles are an option, never the only basemap.
7. **Accessible by default.** WCAG 2.1 AA contrast, 44 px touch targets, keyboard reachable,
   visible focus, no information carried by colour alone.
8. **Fast.** No framework, no extra requests on load beyond map tiles.

## Reference

1. Design artifact "Too Flat design": https://claude.ai/artifact/GY79HVYKakxdcd2qNma1vS
   (Mobile list, flat detail screen, tokens). The flat detail screen is the chosen direction.
2. `/mnt/project-files/plans/too-flat-plan.md`: an earlier map-first plan. Input only; its
   open decisions (framework, store apps, commercial use) were never answered.

## Off limits unless Arwin says otherwise

1. New cities or areas (Arwin, 5 Dec 2026: improve the site instead).
2. Changing the route search or scoring as part of site work.
3. Swapping the Klima font, the wordmark or the palette.
4. A framework rewrite (React, MapLibre) or a backend: these are open decisions in the plan.
5. Tracking or analytics that would need a cookie banner.
6. Committing the Mapbox token. It lives in the `HILLHIKE_MAPBOX_TOKEN` env var on Render.

## How changes ship

Render deploys from `main`, so a merge is a release. Work goes on a branch and a pull request
with before/after screenshots and the scorecard result.
