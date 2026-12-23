# Too Flat site brief

The guide for every change to the hosted site: the map app on the home page (`web/`) and the
per-area loop pages (`hillhike/output.py`), both built by `scripts/build_site.py`. Read it before a
site change; the scorecard and backlog sit beside it.

## Who it is for

1. A walker in or near London (and later Arnhem) who wants a properly hilly day hike and can't
   find one by hand. Usually on a phone, often the evening before or at the trailhead.
2. Arwin, the owner, who mostly checks the site on a phone and often has no computer at hand.

## The jobs, in order of importance

1. Find a loop that fits: length, climbing, how far away it starts.
2. Judge it quickly: shape on the map, elevation profile, paved share, where it starts.
3. Take it along: download the GPX (or copy it), and get directions to the start.

## Look (Arwin, 22 Dec 2026)

Playful and modern, after Gumroad, Mux and Passionfroot: not their colours, but how their
palettes are built. One warm neutral ground, one near-black ink, one loud accent used sparingly,
and pale tints for surfaces. Maps should look great and give a real sense of what the hike is
like. The home page is a big map that asks "Let's find a hilly hike near you".

Arwin, 23 Dec 2026: no separate page per loop or area; a picked loop opens on the big map and
the URL says which (`/?loop=london-3`; old `/london/#loop-3` links redirect there). Cards look
like the old loop pages' cards (relief preview, sun climbing tag) and lead with the hill area,
not the start's name. The paved share is not shown on cards: it is always low, so it doesn't
tell loops apart. The logo is type only, nothing outdoorsy: "Too" with "Flat" squashed flat,
in Anybody Black (SIL OFL) drawn at 150% width before squashing, so the horizontals stay heavy
(Arwin asked for a font that looks good flattened). It ships as outlines, not as a web font.
Starts show as signs, not words: P for a car park, a train for a station.

Copy rule (Arwin, 23 Dec 2026): no explanatory filler, no taglines, no "how it works" lines
("Hilly loops · GPX · free", "Every footpath around a city, searched…", "A loop over paths
with almost no tarmac…"). Keep headlines, labels, numbers, errors and the required credits.
If a sentence only explains or sells, delete it.

Arwin, 23 Dec 2026: more cities are welcome again, bigger cities in fairly flat country, since
that is where the audience lives. Another thread generates them; the site has to hold up with
several cities and many more loops (the map, the list and the area buttons). Beyond Europe too
(New York is planned after Paris), so US loops need miles and feet.

## Principles

1. **Phone first.** Every screen is designed at 390 × 844 first, then widened.
2. **Routes before chrome.** The first route is visible without scrolling on a phone.
   Explanations, credits and filters fold away until asked for.
3. **The map and the list are one thing.** Tapping either selects the same loop in both.
4. **Numbers are the content.** Length, climbing and climbing per km are large, aligned and
   tabular; labels are small.
5. **Ink and sun.** Warm paper ground #F4F1E9, white surfaces, ink #1E2B22, sun #E9A23B for the
   one primary action per screen and the climbing tags, sun ink #93520F for small text accents.
   Landscape tints for surfaces and relief: moss #D6E6C5, sky #CFE2EA, heather #E7D7EA,
   clay #F2D8C2. Pill buttons with an ink outline and a hard offset shadow on hover; cards 14 px.
   Type (Arwin's pairing, 23 Dec): Outfit Semi Bold for headings, hike names and figures (OFL,
   bundled); Switzer for text (Fontshare's ITF Free Font License, loaded from Fontshare's CDN, not
   committed), Light only for running text at body size, heavier for labels and buttons.
   Uppercase tracked labels for small headings.
6. **Works anywhere.** Each area still gets one self-contained page that works offline and in
   sandboxed viewers (CLAUDE.md), at `/<area>/offline.html`; `/<area>/` redirects to the app. The map app may use online tiles, but never depends on a
   paid service: without the Mapbox token it draws its own relief from open terrain tiles.
7. **Accessible by default.** WCAG 2.1 AA contrast, 44 px touch targets, keyboard reachable,
   visible focus, no information carried by colour alone.
8. **Fast.** The loop pages use no framework. The app loads one index (about 40 KB) and fetches
   a loop's detail only when it is opened.

## Stack (decided with Arwin, 22 Dec 2026)

1. The loop search stays in Python and publishes static data; no backend.
2. The app: Vite, TypeScript, React, MapLibre GL. Follow the modern-web-guidance skill.
3. Phones: an installable web app first, Capacitor around the same code for the stores later.
4. Scope: finding hikes only. On-hike navigation is left to the apps that already do it well.
5. Styling (Arwin, 23 Dec 2026): plain CSS with tokens for colour, spacing, type and radii; one CSS
   file per component (plain global CSS named after it, not CSS modules: the site checks select on
   class names); React Aria Components for behaviour (combobox, choice chips, dialogs);
   Storybook for every shared component. **Never Tailwind.**
6. Storybook runs locally only (`cd web && npm run storybook`), never in CI or the site build.
   A new or changed component gets a story for each state, and `scripts/story_check.js` runs the
   site's checks (axe, cut-off controls, cursors) on every story at phone and desktop width.

## Reference

1. Design artifact "Too Flat design": https://claude.ai/artifact/GY79HVYKakxdcd2qNma1vS
   (Mobile list, flat detail screen, tokens). The flat detail screen is the chosen direction.
2. `/mnt/project-files/plans/too-flat-plan.md`: the map-first plan, sections 1 to 7.

## Off limits unless Arwin says otherwise

1. Changing the route search or scoring as part of site work.
2. Changing the wordmark again (Arwin asked for the type-only one on 23 Dec).
3. A backend or server-side search.
4. Tracking or analytics that would need a cookie banner.
5. Committing the Mapbox token. It lives in the `HILLHIKE_MAPBOX_TOKEN` env var on Render.

## How changes ship

Render deploys from `main`, so a merge is a release. Work goes on a branch and a pull request
with before/after screenshots and the scorecard result. Arwin allows merging a change that
passes. A round is finished only after a clean-up, QA and maintenance pass (dead code, stale
docs, unused files, the checks below, a look at every screen on a phone and a desktop), the
merge, and a check that the live site deployed. Arwin hears about a round only then.

**Look one step up (Arwin, 23 Dec 2026).** Every change ends with a look at the whole screen, on a
phone and on a desktop, not only at the new thing. Ask what can be merged, moved or removed, so
controls don't pile up as a row of buttons. This covers what other threads add to the screen too.
Example: "Use my location" became "Near me" inside the search box, filters became quiet text, and
the unit switch went beside the logo.

**Nothing cut off (Arwin, 23 Dec 2026).** QA includes `clipped` in `scripts/site_check.js`: every
control and card on screen, at phone width, in each state (home, place, located, open loop), must
not be covered, clipped by an ancestor or have its text cut. A half-blank preview counts too.

**Units.** Kilometres and metres, or miles and feet, with a small switch beside the logo. The
default follows the browser's region; a choice is remembered on the device.
