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

## 23 Dec 2026, round 2: Arwin's feedback, stricter scorecard

Arwin's feedback on round 1: one map, no separate loop pages; the old pages' cards on the map;
the hill area instead of the start's name; no paved share on cards; the pull tab doesn't work;
a better logo with nothing outdoorsy. The coordinator asked for a stricter scorecard first.

Scorecard version 3 (100 points, a third on the maps). Measured with the same script before and
after: automated **45 → 70** of 80; by eye M6 3 → 5 and look 7 → 8; total **55 → 83**.

1. **Scorecard v3** (`SCORECARD.md`, `scripts/site_check.js`): retires the area-page checks, adds
   reload and old-link checks, the sheet drag, and map checks (previews, loop in view, start and
   direction, profile linked, steepness). Headroom left: M4 and M5 (0 of 10), M6 5 of 10.
2. **One map.** `/london/` and `/london/#loop-N` redirect to `/?area=london` and
   `/?loop=london-N`; the offline single-file page moved to `/london/offline.html`. The detail
   panel lost its "Open the loop page" link.
3. **Cards** show the loop on its hill area's relief image (shipped scaled down, 48–84 KB each),
   with the sun climbing tag, the hill area as the title, the start type and distance, length
   and climbing per km. The preview slides over the relief so there is no blank strip. The paved
   share is gone from cards and the detail.
4. **Pull tab:** it was a tap-only button; dragging it did nothing, and the browser took the
   drag as a scroll. It now follows the finger (pointer capture, `touch-action: none`), snaps
   to the nearer end or the flick direction, and still toggles on a tap. Closing the sheet
   refits the loop to the whole screen.
5. **The map conveys more:** chevrons for the walking direction and a big ring at the start.
6. **Logo:** "Too" with "Flat" squashed flat, in the app, the offline pages and the fallback
   landing page; favicon "TF" squashed on sun. Tried and dropped: spirit levels (read as toggle
   switches), a ball on a line, a sun dot.

By eye: M6 5, the loop on terrain with start and direction, but nothing yet says where the
climbs are. Look 8: the cards finally show the hikes; the logo is small at 20 px on a phone.
Must-not-break: pytest 19 passed; offline page opened with `file://`, 11 loops, no errors.

## 23 Dec 2026, round 3: the sheet on Arwin's phone, cards, start signs

Arwin's screenshot (Android, in-app browser) showed the desktop layout on a portrait phone: the
browser reported a desktop-wide viewport ("desktop site" mode), so the width-only rule never
gave the bottom sheet, and there was no pull tab at all. The tab also couldn't pull the sheet
higher than half, and after locating, `scrollIntoView` scrolled the whole page under the
half-open sheet.

Automated 70 of 80 (same as round 2, but F6 is now stricter: real touch events, drag up to full
height, and a "desktop site" phone; the live site would fail those). By eye unchanged: M6 5,
look 8, total 83.

1. **Sheet:** used on any portrait touch screen as well as narrow windows (`SHEET_QUERY`). Three
   stops, full, half and closed; it follows the finger and a flick carries on to the next stop.
   A drag no longer swallows the next tap. `.app` clips instead of hiding overflow, and the list
   scrolls only inside the panel.
2. **Desktop panel** is as tall as its content, so no empty card below the profile.
3. **Starts as signs:** a blue P for car parks, a train for stations, with the name beside it.
4. **Map credits** open clear of their 44 px button (the rules now beat MapLibre's own CSS).
5. **Brief:** new cities are no longer off limits; the home page has to hold many of them
   (now first in the backlog).

## 23 Dec 2026, round 3b: a font that flattens well, drag the whole sheet

1. **Logo:** Arwin asked for a font that looks good flattened. Squashing Bricolage thinned its
   horizontals while the verticals stayed heavy. Compared at 20 and 40 px: Anybody at 150%
   width, Dela Gothic One, Unbounded, Krona One, all squashed. Picked Anybody Black: "Too" at 85%
   width, "Flat" at 150% width and 66% height, so it reads deliberately flat, not distorted. It
   ships as SVG outlines (no extra font download); the favicon is the flat F on sun.
2. **Sheet:** any part of the sheet drags it on a touch screen, not just the tab. When the sheet
   is full the list scrolls, and pulling down from the top of the list brings the sheet down.
   Taps on buttons and cards still work. Checked with real touch events (CDP): drag the heading
   up to full, scroll the list, pull down at the top to close, tap a card.

Automated 70 of 80 (F6 now drags the sheet's heading, not the tab). No JS errors, no axe
violations, no small targets.

## 23 Dec 2026, round 3c: no filler copy

Arwin: remove the explanatory lines. Gone from the app: "Hilly loops · GPX · free", "Every
footpath around a city, searched…" and "A loop over paths with almost no tarmac, never out and
back." Gone from the offline pages: "Loops only · at most 10% paved" in the header, "tap one for
the GPX" after the count, and the explanation in "About this map" (the map legend stays). The
fallback landing page lost its tagline and fact chips. Kept: headlines, labels, numbers, error
messages and the required data credits. The copy rule is in `BRIEF.md`.
Automated 70 of 80 unchanged; pytest 19 passed; offline page opens with `file://`, no errors.

## 23 Dec 2026, round 4: search and filters for many places

Arwin: with more places coming, a row of city buttons won't do. The city buttons are gone.

1. **Place search** beside "Use my location": a city we have jumps straight to it (no lookup);
   anything else (a town, a postcode) goes to Photon (OpenStreetMap data, no key, CORS) only
   when the visitor presses search, and lists the loops nearest that place. Too far from any
   loop, the "request an area" form opens.
2. **The list follows the map:** with no place chosen, it shows the loops whose starts are on
   the visible part of the map (not under the panel), steepest first, or the nearest to the
   map's centre when none are in view.
3. **Filters:** length (under 15, 15–25, over 25 km) and climbing (30+ or 40+ m per km).

Scorecard F1 now includes a place search (the geocoder is answered locally in the check).
Automated 70 of 80; no JS errors, no axe violations, no small targets.

## 23 Dec 2026, round 4b: a normal place dropdown

Arwin: the place search only showed it worked if you typed London. Now the search box is a combobox:
a tap lists the places we have loops for, typing suggests any town or city (Photon, debounced, place
results only, biased to the map), and each suggestion says how many loops start within 40 km or how
far the nearest is. Picking a far place fits the map to it and its nearest loops. On phones the sheet
goes full while typing and back to half after a pick. The map fit now waits for the sheet to settle
(it was measured against a full sheet and did nothing). Clear is a real pill button. Automated 70/80,
no JS errors, no axe violations.

## 23 Dec 2026, round 4c: length filter ready for 5 km loops

Arwin dropped the minimum loop length to 5 km. The length filter now has under 10, 10–15, 15–25 and
over 25 km, and only lists lengths that some loop has, so today it shows 15–25 and over 25 and the
short bands appear by themselves once short loops are published. Automated 70/80, no errors.

## 23 Dec 2026, round 4d: units, and one step up on the finder

Arwin: let people use other units with a small toggle, and keep reassessing whole screens so they
don't become rows of buttons. Kilometres/metres or miles/feet now switch with a small km|mi pill
beside the logo; the default follows the browser's region (US, LR, MM get miles) and a choice is
remembered in localStorage. Every number goes through `web/src/units.ts` (cards, detail, profile,
filters, dropdown). Looking at the whole finder: the big "Use my location" button and the search
field were two rows, the filters two bordered pills, the units would have been a fourth row. Now
"Near me" sits inside the search pill, the filters are quiet text with a caret right under it,
and the unit switch lives on the map since it applies to every screen. The whole-screen look is a
rule in BRIEF and a clutter line in the scorecard's Look. Automated 70/80, no JS errors, no axe
violations, no small targets. Look 8 → 9: one control for where, two quiet ones for what.

## 23 Dec 2026, round 5: new loops made on the phone

The phone search module (web/src/search/, PR 23) is on main. Where a chosen place or the visitor's
location has map data (south-east England for now), a dashed "New loops from Dorking" button sits
above the list: one action, no new filters (the length filter maps to the search's lengths, 10–20 km
with none). Loops stream in under "Making loops… n so far" with Stop; when none pass, one line says
why (tarmac, length, or try nearer the hills). A made loop opens like any other, with a GPX built in
the browser and a ?loop=r-… link that rebuilds the identical loop elsewhere. Dorking test: 5 loops
in about 12 s in headless Chromium, download and shared link OK. Automated 70/80, no errors, no axe
violations. Whole screen: one added control, shown only where it works.

## 23 Dec 2026, round 5b: where a made loop starts

The phone search now starts at car parks, stations or path junctions within 3 km of the chosen
point (PRs 29, 30). Made-loop cards show the start like the precomputed ones, with the P or train
sign and the distance from the chosen point in the visitor's units ("Car park · 1.2 mi away").
Links from before the search's settings changed (s3) show the existing "can't be rebuilt" note.

## 23 Dec 2026, round 5c: ready for many cities on two continents

Areas for Cologne, the Ruhr, Birmingham, the Randstad, Paris, New York and Toronto are coming.
The first view now opens on the area nearest the visitor, guessed from the browser's time zone
(no permission, nothing sent), instead of the first area in the index; the place dropdown lists our
places nearest the map first. Checked with a fake New York area: a New York time zone opens on New
York in miles, a London one on London in km. "1 loop" is singular.

## 23 Dec 2026, round 6: Arwin's phone feedback

1. "I don't see how I generate trails": the "New loops" action only showed after picking a place in
   south-east England. Now it is always there: from the picked place, your location, or else the
   middle of the visible map. Outside the area it is disabled with one line, "Not here yet: only
   inside the shaded area", and "Show where", which zooms out to the area, shaded on the map
   (zoomed out only, so close in the view isn't tinted).
2. Card previews were half blank where the hill area's relief image ended. Previews now draw the
   same Mapbox outdoors tiles as the big map (Web Mercator, loaded as cards come near the screen),
   with the relief image as the no-token fallback; the loop keeps clear of the climbing tag.
3. The small map also shows in an opened loop, under the actions.
4. The Clear button was clipped by the scroll box's top edge (its negative margin) and touched the
   card below. Fixed, and `site_check.js` now reports cut-off controls and cards in every state.
5. The place list hangs from the search box as one shape, with a soft divider.
Automated 70/80, no clipping, no JS errors, no axe violations.

## 23 Dec 2026, round 6b: share links that survive updates

Made loops now get their id from the search module's `shareId` (recipe plus a compact copy of the
route), and shared links open through `loopFromShareId`: rebuilt from the recipe while nothing has
changed, else drawn from the copy and labelled "Shared route" instead of a start. Tested both: a
fresh link rebuilds; one with an outdated settings version opens from the copy (8.3 mi, 899 ft).

## 23 Dec 2026, round 7: a distinct "make new loops" flow, sharper maps

Arwin: generating should be its own short flow that asks for your choices. "Make new loops" in the
finder now opens a step in the panel (the map stays in view): From (the picked place, your
location or the map's centre), Length (short 5–10, medium 10–20, long 20–30 km, in the visitor's
units), Climbing (any, 30+ or 40+ m per km), then "Make loops", and the loops come in below with
Stop and Change. The choices start from the list's filters and never change them. The search has
no climbing target yet, so loops below the choice are skipped and the search keeps going (up to
80 tries). Outside the covered area the button is disabled with "Show where".
Arwin: "map looks a little low dpi". 3D terrain drapes the tiles at lower resolution, so the map is
now flat while browsing and tilts into terrain only for an opened loop; on screens above 2.2x the
Mapbox tiles are drawn at 384 px instead of 512 (denser); card previews pick the tile zoom at or
above their size. Mapbox itself can't be reached here: checked with stand-in tiles at 3x.
Parked by Arwin, then back in as optional: an exact starting point, with nearby loops if it
yields nothing. Waits on the search side.

## 23 Dec 2026, round 7b: exact start point

Arwin: an exact start should be an option, with nearby loops when it yields nothing. "Make new
loops" now asks Start first: "Around <place>" (the area search, as before) or "Exact spot", which
puts a sun-coloured pin on the map; a tap moves it, and it can be dragged. The search (PR 45) starts
at the pin snapped to the nearest path; if 12 tries give nothing it goes on from the starts nearby,
and the list says "Nothing from that exact spot. These start nearby." Checked: a pin near Box Hill
gave 5 loops from the pin in about 5 s; a pin in the flat Thames valley at Henley fell back to 4
loops from car parks 2.6–3 mi away. site_check 70/80, nothing clipped, no axe issues.

## 23 Dec 2026, round 7c: quieter map credits

Arwin: "smaller disclaimer and align it properly". The credits were a 44 px white pill with the info
button off-centre. Now a 24 px, translucent pill with 10 px text on one line and the icon centred
on its right end (the button keeps a 44 px target). On phones the credits ride just above the sheet
(closed or half), so they're never hidden under it. Mapbox and OpenStreetMap credits unchanged.
site_check 70/80, nothing clipped.

## 23 Dec 2026, round 8: map layers, a panel that folds away, quiet hints, cursors

Arwin's asks, in one pass:
1. Map layers: one small button under the zoom buttons opens Map, Satellite (Mapbox imagery, only
   with a token) and Steepness. Steepness is drawn in the browser from the open elevation tiles:
   slopes from 8% in four bands (8, 12, 18, 25%+) whose colours darken with the slope, so the order
   reads for colour-blind visitors; a small legend shows while it is on; zoom 10 and in. On
   satellite the loops turn white with a dark edge, and only the imagery's credits show.
2. Desktop: the panel folds away with the bar's button or P (not while typing), remembered.
3. Hints vs warnings: Note.tsx has Hint (quiet text) and Warning (the tinted box, only for things
   that went wrong). The exact-spot hint is quiet, and after the pin moves it names the nearest
   place ("Start near Westhumble", Photon reverse lookup).
4. Cursors: one rule in base.css (hand on everything that acts, arrow elsewhere); site_check now
   fails any control without the hand cursor, or a panel with one. Chips get a hover state.
5. Look-alike made loops (#49): a better twin takes the earlier loop's place and name; if that loop
   is open, the swap waits until the visitor goes back.
6. Map credits wrap instead of running off a narrow screen.
New cities (#36) checked here: New York 11, Paris 24, Birmingham 18 loops show on the map and list.
site_check 70/80, nothing clipped, no axe issues, no cursor faults.

## 23 Dec 2026, round 9a: Storybook

1. Storybook 11 in web/ with 33 stories: Note (hint vs warning), Choice, LoopCard, Basics (bar,
   start signs, profile, buttons), LayerSwitch, Detail, MakeFlow (every step), Finder. Fixtures
   are real loops (London, New York) with their relief previews.
2. scripts/story_check.js runs axe, the cut-off check and the cursor check on every story at 390
   and 1440 px: 0 faults. It found the list-heading styles living in Finder.css while MakeFlow
   used them too; they moved to base.css.
3. The remaining warnings (location blocked or failed, shared loop gone, nothing found) use Warning.
4. Per-component plain CSS files instead of CSS modules, because site_check selects on class names.

## 23 Dec 2026, round 9b: Mapterhorn and a satellite fix

1. Satellite: Arwin's phone loaded nothing. It now uses the Mapbox styles endpoint
   (satellite-v9), the same one the map itself loads from with this token.
2. Relief, 3D terrain and steepness come from Mapterhorn (Arwin, 23 Dec), credited "© Mapterhorn".
3. Steepness only over laser data: a tile is drawn when Mapterhorn has a zoom-15 tile at its
   centre (laser only), from zoom 12. Elsewhere, such as the Veluwe, the legend says "No
   steepness data here yet"; zoomed out it says "Zoom in to see steepness". Slopes are taken over
   about 20 m so banks and cuttings in laser data don't speckle the map.
4. The credits pill keeps its text clear of the 44 px info button.
5. scripts/mapterhorn_mirror.py serves the same tiles locally for checks where the host is blocked
   (MAPTERHORN_MIRROR=http://localhost:8002). site_check 69/80: the only change is the inline
   "© Mapterhorn" link counted as a small target (inline links are exempt in WCAG 2.5.8).

## 23 Dec 2026, round 9c: React Aria

1. react-aria-components 1.23 under the place search (ComboBox), the choice chips (RadioGroup)
   and the map-layer menu (MenuTrigger with single-selection Menu). The look stays ours.
2. The place list hangs inside the search (portal container) and is placed by CSS, so it moves
   with the phone sheet when the field takes focus; React Aria's own placement was left behind.
   Enter with nothing highlighted still takes the top suggestion.
3. Keyboard checked: arrows through places, Enter picks; Enter opens the layer menu, arrows and
   Enter pick a layer; arrows move between chips. site_check 69/80 with no faults; 34 stories 0 faults.

## 23 Dec 2026, round 10a: Arwin's afternoon feedback

1. Generating hikes (renamed from "Make new loops"; icon: a loop half drawn, half to come):
   no cards until the search is done. Meanwhile the settings fold into one line, the map draws
   each hike the search keeps along its route (older ones stay as faint trails, other loops step
   back), a pulse marks the start, five pips fill per hike kept and a thin bar shows routes tried.
   The finished hikes arrive together. Reduced motion: no drawing, pulse or stagger.
2. Choices in that step are one-line segmented controls with the unit in the row's label.
3. Steepness is an overlay toggled on top of Map or Satellite, from zoom 11 (an opened loop's view),
   smoothed instead of pixelated when zoomed in.
4. Opened loop: preview and profile first, then Download, Directions, Share (site_check now accepts
   Download one short scroll away). The preview uses the full route. Tapping the start's name brings
   the loop back into view and pings the start.
5. Place search: "N loops" within 30 km, else "Generate hikes here" where hikes can be generated
   (picking it opens that step there), else "No loops yet", listed last. No distances.
6. 3D terrain exaggeration 1.35 → 1.8; the hillshade is unchanged.
site_check 69/80, no faults; story_check 34 stories, 0 faults.

## 23 Dec 2026, round 10b: steepness grades and a calmer home panel

1. Steepness grade (Arwin: four levels, shown as four bars): Rolling under 25, Hilly 25–35, Steep 35–50,
   Very steep 50+ m per km. Over the 148 live loops that splits 32 / 44 / 55 / 17, so no level swallows
   the list. Cards show length and grade on the map picture, bottom right; the opened loop keeps the exact rate.
   The list filter and the generate step use the same grades (Any | Hilly+ | Steep+).
2. Home panel, after "getting close to being messy": Near me is a round icon in the search pill; one line
   over the list holds its heading, Clear and a single Filter (length and climbing in a popover, with a count
   when set); "Generate your own hikes" is the first card of the list. Three blocks instead of five.
3. After Near me the panel scrolls just enough to show the nearest loop whole (the new first card pushed it
   below the fold: F2 dropped to 0 and is back).
4. Checks: site_check 69/80 (unchanged; only the Mapterhorn credit link counts as small), 37 stories with 0
   faults, generate run 5 cards at the end and none during, keyboard and place-search runs clean.

## 23 Dec 2026, round 10c: surface strip

1. Opened loop: a thin strip under the profile, on the same distance axis, coloured path / gravel / tarmac,
   with the distance of each; stretches without a surface tag in OpenStreetMap are hatched and the legend says
   "guessed". Data: "surface": [[from_m, class, source], ...] in loops/<id>.json (PR 60) and on phone-made
   loops (PR 61). Loops without it show no strip.
2. Big map: the opened loop's tarmac stretches are drawn as dark dashes over the route.
3. Phones: the small map in an opened loop is flatter (3:1, no room kept for a tag), so Download GPX stays
   within one short scroll with the strip added (F5 had dropped to 4).
4. Checks: site_check 69/80, 38 stories with 0 faults.

## 23 Dec 2026, round 10d: search box on phones

1. The place list showed nothing for about 0.7 s after tapping the search box: React Aria keeps an overlay
   at opacity 0 until its trigger stops moving, and the sheet was still sliding up. The list is placed by CSS,
   so that wait is overridden; it is visible from the first frame.
2. After picking a place the sheet stayed full: React Aria returns focus to the field after a tap on an
   option, which reopened the list and sent the sheet back up. The field now drops focus after a pick, so
   the keyboard and list close and the sheet comes down to half.
3. Checks: site_check 69/80, keyboard run clean.

## 23 Dec 2026, round 10e: where "Generate your own hikes" sits (on trial, revert this PR alone)

Arwin: landing with a big generate button under the search box makes the first choice confusing, and
where hikes already exist people should see those first (they are vetted). Now:
1. Visible area has hikes (landing, a searched or located place with hikes within 30 km, hikes in view):
   hikes first, then a quiet "Generate your own hikes" line after the third (after the last if fewer).
2. No hikes in view but generating works there (searched, located, or zoomed in to 10+ by hand): it is the
   first card and names the place ("around Westhumble", via a Photon reverse lookup; "near you").
3. Generating doesn't work in the visible area: the line asks for a place first (focuses the search, with a
   hint); picking a place where it works opens the generate step.
Checks: site_check 69/80, 40 stories with 0 faults, generate run clean.

## 23 Dec 2026, round 10f: steepness range, disclaimer, generating outside its areas

1. Steepness filter: any mix of the four grades as one row of toggles (none = any), in the Filter popover and
   in the generate step (Arwin: steeper isn't always better; easier hikes must be findable). The phone search
   needs no change: found loops outside the picked grades are skipped, as before with a minimum.
2. Disclaimer (Arwin: own responsibility): "Based on map data. Check the route yourself and hike at your own
   risk." One quiet line under the buttons of an opened hike, and in every GPX description (published files
   via export_web_data.py, phone-made files in Detail). The wording lives in web/src/copy.json only.
3. "Generate your own hikes" always opens the generate step. From Cologne the old "pick a place first" just
   put Arwin back in the search box; outside the covered areas the step now says so and offers the areas
   ("Around London", "Around Arnhem") and a place search, then carries on to length and steepness.
4. Checks: site_check 69/80, 39 stories with 0 faults, keyboard run clean, pytest 29 passed.

## 23 Dec 2026, round 10g: generate icon direction

1. Arwin: the generating icon went "the wrong way round". It drew clockwise; it's now mirrored so the dotted half draws in anticlockwise, from the top down the left side to the start dot.

## 23 Dec 2026, round 11a: Top pick (trial, behind a switch)

1. `?toppick=1` turns it on for that browser (remembered), `?toppick=0` off. Visitors see nothing new.
2. With it on, the visible list goes by quality score `q`; at most one Top pick leads it: the leader of its length class (5–12, 12–20, 20–30 km) furthest ahead of its runner-up, by at least `top_pick_margin`. Taller picture, a small "Top pick" label, the two `qwhy` reasons under the name.
3. Around Arnhem it picks Posbank 19.9 km, as the ranking thread expected. Story Finder/TopPick; 40 stories, 0 faults; site check 69, unchanged.

## 23 Dec 2026, round 11b: Your hikes, kept on the phone

1. Arwin approved the plan: no accounts, no new screen. Every generated hike is saved in localStorage (`tf-mine`, route included so it opens after a map data update; newest 25 kept, about 80 kB each).
2. They sit on the map and in the list with the published hikes, marked with the generate icon. Tapping the search box shows "Dorking · Your 5 hikes" first (up to three places). An opened one has "Remove from your hikes".
3. One device only; clearing browser data removes them; the share link moves one. 41 stories, 0 faults; site check 69; pytest 31 passed.

## 23 Dec 2026, round 11c: glass trial (behind a switch)

1. `?glass=1` turns it on in that browser (remembered), `?glass=0` off. Visitors see nothing new.
2. Logo, unit switch, panel button, layer button, compass, map credits and the length/grade pill on cards get a light glass: 72% white, 14 px blur, a thin light edge. .58 went murky over dark (satellite-like) imagery; the unpressed unit label moves from --mute to --ink2 for contrast. Panel and sheet stay solid.
3. Solid without backdrop-filter support or with prefers-reduced-transparency.
4. Fewer controls: with glass on, the + and − buttons go on wide screens (scroll, double-click and pinch zoom); the layer button moves up under the compass. Phones already had no zoom buttons.
5. Flags share `flag()` in model.ts. Satellite and Mapbox can't be reached from the sandbox, so contrast was checked over a dark striped stand-in.

## 23 Dec 2026, round 11d: when a covered place gives nothing

1. Generating now covers Rhine-Ruhr, Birmingham and New York too (PR 72, the phone search thread); the outside-coverage regions list picks them up from the tile indexes on its own.
2. Where a covered place gives no hikes (mostly tarmac, as in the Ruhr valley), the warning now has up to two buttons for the nearest hill areas with published hikes within 40 km ("Try Siebengebirge"); a tap moves there and goes back to the choices. Story MakeFlow/NothingFound; 41 stories, 0 faults; site check 69. Witten gave 1 hike in a live test.

## 23 Dec 2026, round 11e: glass trial didn't show on Arwin's phone

1. The glass rules sat inside `@media (prefers-reduced-transparency: no-preference)`. Browsers that don't know that feature (Firefox, Samsung Internet and others) treat it as false, so the trial looked exactly like before. The rules now apply whenever backdrop-filter works; `reduce` switches back to solid.
2. Made clearly see-through: 60% fill, 10 px blur with a little extra saturation and brightness.

## 23 Dec 2026, round 12: Top pick for all, honest counts, native filter panel, touch hover

1. Top pick is on for every visitor (Arwin, 16:35 UTC); `?toppick=0` still turns it off.
2. Place search: an area's count is now the hikes in its bounds that pass the current filters, so
   "Arnhem 13 loops" leads to "13 on this map". React Aria cached each option's text by object, so
   options are rebuilt fresh on every change.
3. Filter panel: a native `popover` anchored to its button with CSS anchor positioning
   (`position-area`, flips above when there is no room), fading and scaling from the button with
   `@starting-style` and `transition-behavior: allow-discrete`. No JavaScript positions it. Browsers
   without anchor positioning get the browser's centred popover. React Aria stays for the controls
   inside.
4. Touch: hover looks only for a real mouse (`@media (hover: hover) and (pointer: fine)`); cards
   highlight from `pointerType === 'mouse'` or keyboard focus only, so one card at most and nothing
   left stuck after a scroll; a short pressed look on tap.
5. Glass preview (`?glass=1`, still a preview): the layer menu and filter panel join the glass
   family, fuller (84 %) so their text stays readable over satellite. Neither sits inside another
   blurred element.
6. site_check: the place-search check skips the top pick (it leads by quality, not distance); map
   credit links are inline text and exempt from the target size. 70/80, 41 stories, 0 faults.

Modern web guidance used: `viewport-aware-dropdowns` and `animate-to-from-top-layer` (filter
panel), `natural-interactions` (hover only for fine pointers, pressed state on touch). No guide
covers glass or backdrop-filter; checked with a search and the full list.

## 23 Dec 2026, round 13: sharp map labels, glass for all, opened hike tidy-up

1. Map labels: the Mapbox background is raster tiles with labels baked in, stretched up to 1.4x
   between whole zoom levels, which made names and road shields look big and soft on desktop.
   The map now settles on a whole zoom level after each move (the nearest level for a visitor's
   own zoom, one level out for a fit the site makes so nothing gets cut off).
2. Glass is on for everyone (Arwin's pick); the `?glass` switch is gone. glass.css loads after the
   components' CSS so it wins without extra specificity; Storybook loads it too.
3. Opened hike: "All loops" sits on its own sticky strip; the climbing tag is gone (the figures
   below already say it). Steepness shows the four bars and the word instead of m per km.
4. Steepness choice (filter and generate step): "Any" first and on when no level is picked, bars
   above the words so five segments fit at 360 px. The filter panel no longer inherits the list
   heading's small capitals ("ANY" in the length row).
5. Folding the desktop panel away leaves the map where it is.
6. No tarmac dashes on the map route (Arwin: the surface strip under the graph is enough).
7. site_check 70/80, 41 stories, 0 faults.

Modern web guidance: `state-aware-sticky-headers` (scroll-padding-top so focus never hides under
the sticky strip). No guide for a multi-select "Any" segment; checked `forms` and `menu`.

## 23 Dec 2026, round 13b: nearest list, roomier steepness choice

1. "Nearest to …" lists stop at 150 km (Woerden showed a New York top pick at 5842 km). The top
   pick there only comes from the closest hikes (within 1.5x the nearest, at least 25 km, at most
   80 km). When a filter leaves nothing nearby: "No hikes nearby with these filters" and a Reset.
2. Steepness choice: the filter panel is 400 px wide, segments size to their word and every
   label stays on one line (fits 360 px phones in the generate step too); Any is a pill.
3. site_check 70/80, 41 stories, 0 faults.

## 23 Dec 2026, round 13c: Outfit + Switzer

Arwin's pairing, live directly (no preview: Arwin, 23 Dec). Outfit Variable (OFL, fontsource) for
h1, hike names and the figures; Switzer 300–700 from Fontshare's CDN for everything else, Light
only for the lede. Bricolage removed. The Switzer licence page couldn't be read from the sandbox
(Fontshare's site needs JavaScript, its PDF host is blocked), so the files are not committed and
load from Fontshare as its embed code intends. The logo is unchanged. axe clean, site_check 70/80,
41 stories, 0 faults.

## 23 Dec 2026, round 13d: "Flat" fallen over

Arwin: "Flat" lies on the floor, seen from standing height. The letter outlines are projected in
perspective (lines stay lines; the curves are cut into eight steps each), viewer 2.5 letter
heights back from the feet, depth foreshortened to 0.72. Tried five tilt settings by eye at large
and header size; this one reads best at 20 px. Same paths in Logo.tsx and hillhike/output.py.
The favicon (an F mark) is unchanged.

## 23 Dec 2026, round 13e: 404 page

1. `build_site.py` writes `site/404.html`. Render serves it with a 404 status for any path without a file; the service has no catch-all rewrite, so keep it that way. Old `/<area>/` redirects are untouched.
2. Design (Arwin: loop motif; then "the 0 an unclosed loop, the 4s normal"): "404" drawn in the map's route style over faint contours; the 0 starts at the orange dot and stops short of it. Draws once; still for reduced motion. One button back to the map.
3. `?loop=<id>` for a published hike that no longer exists: the list shows "That hike is no longer listed. These are the hikes nearby." and the map moves to its area (`?area=`).
4. modern-web-guidance: searched for error pages and SVG line drawing; no guide covers them. Motion follows the existing reduced-motion rule.
5. site_check 70/80, no faults; pytest 31 passed.

## 23 Dec 2026, round 13f: one type family, quieter labels, 404 tweaks

1. Logo redrawn from Outfit ExtraBold (800) outlines, same fallen-over perspective; "Flat" 130% wide (Outfit is wider than Anybody, so less stretch). Anybody and Bricolage Grotesque are gone: the offline area pages embed Outfit (OFL) instead. Only Outfit and Switzer remain. Favicon is a drawn F, unchanged.
2. Small-caps labels (list count, Length/Climbing/Steepness, choice labels): weight 400, tracking `--caps-track` = .016em (about 0.21 px at 13 px), one token.
3. 404: heading "Sorry, this path leads nowhere" in Outfit, the line under it removed, the new logo.
4. site_check 70/80, no faults; pytest 34 passed.

## 24 Dec 2026: tilt on request only (Arwin's asks; self-started rounds stopped)

1. Opening a hike keeps the current angle (no automatic 52° slant).
2. A "3D" button under the compass toggles that slant (pitch 52, bearing -12); `aria-pressed` follows the map. Desktop only, like the compass; phones tilt with two fingers.
3. Ctrl + drag tilts and rotates (MapLibre's own). Cmd + drag does the same on a Mac: a Cmd press on the map is passed on as a Ctrl press, since Ctrl + click is a right click there. Checked in Playwright: Cmd drag → pitch 30, bearing -64.
4. Layer button moved down to sit under the 3D button.

## 24 Dec 2026: logo part of the pane (own PR, revert alone)

1. The logo has no pill or glass (Arwin: it isn't a button). Desktop with the pane out: the bar becomes the pane's top row, logo left, km/mi and the fold button right, plain. Pane folded and on phones: the logo sits on the map with a light paper-coloured halo.
2. Opened-hike labels (Length, Climbing, Steepness): weight 600; "on this map" stays 400.

## 24 Dec 2026: one filter for list and map (own PR)

1. The filter now decides what the map shows too: published and saved hikes that don't match leave the map. An opened hike and hikes being generated stay.
2. Filter is a round button beside the search field (count badge when set), no longer in the "on this map" row.
3. With the pane folded (desktop) or the sheet closed (phone) and a filter on, a tag under the logo says it ("Very steep · 6–9 mi"): tap opens the pane and the filter, × clears.
4. One rule for all small-caps labels (base.css): weight 600, `--caps-track`.
5. site_check 70/80; Playwright: Very steep → map 51 → 7 hikes, tag shown when folded.

## 24 Dec 2026: rotation and the compass (own PR)

1. Ctrl/Cmd + drag is our own handler (MapLibre's drag-rotate is off): dragging right now turns the map the other way, as Arwin expected; up/down tilts as before.
2. "3D" tilts only (pitch 52), never changes the bearing.
3. The compass is a plain reset button (north up, flat); its needle shows bearing and tilt. No dragging on it.

## 24 Dec 2026: less round overall (own PR)

1. `--radius` = .5rem for the pane, sheet, cards, search field, filter button, menus, tags and buttons; `--pill` now follows it. Nested items (km/mi buttons, choice segments, locate button, place-list badges) use `--radius-s` = .375rem. Tiny things stay round (`--round`): filter count, progress pips and bar; map markers untouched.

## 24 Dec 2026: smooth zoom, still sharp (own PR)

1. The whole-zoom snapping from PR 78 is gone (wheel, trackpad, pinch, fits).
2. MapLibre switches raster tile levels halfway between zooms, so a tile shows at 0.71–1.41x its tile size. The 1024 px @2x Mapbox images now get tile size 384 (screens up to 2x) or 320 (denser): never enlarged on 2x screens, at most 1.3x on 3x phones. Baked-in labels come out about a quarter smaller, which also answers "labels oversized". Same for satellite. More tiles per screen: roughly 1.8x the requests of 512.
3. Not verifiable here (Mapbox is blocked in the sandbox): needs Arwin's eyes.

## 24 Dec 2026: "Show where it works" (Arwin)

1. Outside the regions where generating works, the generate step now says so in one line and offers one button, "Show where it works", instead of a list of region buttons.
2. The button zooms the map out to every region, hides the hikes, and draws each region as a dashed outline with its name as a tag. Tags that would overlap at the current zoom merge into one "N regions" tag that zooms in on them, so names stay readable and tappable at world zoom. The regions come from the published tile indexes, so new ones appear by themselves.
3. Tapping a region zooms to it and opens the generate step there. "Back to the hikes" brings the hikes back and returns to the view the visitor left. While picking, the step shows only that hint and button.
4. Modern web guidance: checked `accessibility` (live regions, label in name). The merged tag's accessible name starts with its visible text ("6 regions: London, …"); the pick hint is a polite status, not an alert.
5. Checks: phone and desktop walkthrough from Munich (outside coverage) to Arnhem and back, no page errors; site_check 70/80 as before; tests 34 passed.

## 24 Dec 2026: map comparison page (Arwin asked about a map drawn live)

1. /compare-map.html (not linked, noindex): the map as it is now (Mapbox raster pictures) beside the same view drawn live from vector tiles, kept in step. The right side switches between Mapbox Outdoors (vector, direct HTTPS addresses as Mapbox documents for MapLibre) and OpenFreeMap Liberty. Place buttons and a 3D toggle.
2. Built because every tile host is blocked in the sandbox, so pictures can't be made here; Arwin judges on their own phone and desktop before anything switches. Mapbox's v12 styles load with validation off; layers MapLibre can't draw are skipped.

## 25 Dec 2026: sticky search on desktop, comparison page fix (Arwin)

1. Wide screens: the search row and the list heading ("32 on this map", Clear) stay in view under the logo row while the list scrolls; the headline scrolls away. A divider appears only once they are stuck.
2. Modern web guidance: `state-aware-sticky-headers`. The stuck divider uses a scroll-state container query on the sticky wrapper's child (Chrome/Edge 144+; elsewhere it sticks without the divider, as the guide recommends), and the scroll box gets scroll-padding-top so focused cards aren't hidden under it. Sticky top is -24px to cover the scroll box's own top padding.
3. A new place, Near me, or Clear now starts the desktop list from the top (a list left half-scrolled would hide the nearest hikes under the sticky search). Phones keep their own behaviour.
4. /compare-map.html: set the MapLibre worker URL from the build, as the app does; Arwin saw "Worker failed to load" (the default path returned the 404 page).
5. Checks: site_check 70/80 (unchanged), tests pass.

## 25 Dec 2026: the map is drawn live (Arwin chose Mapbox Outdoors vector)

1. With a token, the main map now draws Mapbox Outdoors from vector tiles (web/src/mapboxVector.ts): the style is fetched at start, mapbox:// addresses rewritten to Mapbox's HTTPS ones, and its sources and layers inserted under the satellite layer, so imagery, our shading, steepness and routes stay on top as before.
2. Properties MapLibre doesn't have (Mapbox lighting, symbol elevation, slots) are dropped per property against MapLibre's style reference (@maplibre/maplibre-gl-style-spec, loaded lazily, 38 kB); a layer that still fails is dropped on its own. If the style can't be fetched, the raster pictures come back as before.
3. Satellite hides the vector layers (so only the imagery's credits show) and keeps the style's own hidden layers hidden when switching back. Satellite and the card pictures are unchanged.
4. Checked with a stand-in Mapbox style (Mapbox is blocked in the sandbox): layers in the right order, unknown properties dropped, satellite toggle, no errors. site_check 70/80 (builds without a token). Arwin checks the real look.
5. To revert: remove the addOutdoors call in MapView's load handler and show the 'mapbox' raster layer again.

## 25 Dec 2026: Mapbox wordmark

1. With a token, the Mapbox wordmark (66×17, the SVG from Mapbox's own map library stylesheet) sits just above the text credits, bottom right, on phone and desktop. Their terms ask for it on maps drawn from their tiles. A picture, not a link: the credits beside it already link to Mapbox.

## 25 Dec 2026: one line for an opened hike (Arwin)

1. An opened hike showed two lines: the list's simplified copy (12 m Douglas-Peucker, black) under the full route (orange). The simplified copy is now hidden for the opened hike (feature state `open`), so only the full line shows.
2. The full line and the GPX are the route itself, from OpenStreetMap way geometry, about one point per 20 m (GPX 15 m). Where Mapbox's map draws no path, or a slightly different one, that's Mapbox's map data (it lags OpenStreetMap and leaves out some small paths), not the route.

## 25 Dec 2026: routes follow the bends (Arwin, via the coordinator)

1. Cause confirmed: the published route line kept every fourth 5 m sample (~20 m) and the GPX every third (~15 m), so a straight line between two kept points cut each bend. Measured on three Arnhem loops against the Gelderland OpenStreetMap extract: median cut 0–0.6 m, but on arnhem-1 42 of 919 segments cut more than 5 m and 29 more than 10 m (hairpins).
2. Fix (hillhike/geo.py keep_shape, used in cli.export): keep the same spacing plus every point Douglas-Peucker needs to stay within 1 m of the full 5 m path; coordinates at 6 decimals. Length, climbing and the other figures come from the full path before export, so they don't change.
3. Published files change only when a city's routes are exported again (its build workflow; with the search cache restored it mostly re-exports).

## 25 Dec 2026: blank map behind a VPN (Arwin)

1. Arwin's phone, behind a VPN, showed shading and hikes but no map. The Mapbox style loaded, its tiles didn't, and the fallback only covered a style that failed to load. Now `watchTiles` falls back after 3 failed tiles before any loads (8 after), or when none arrive within 12 s. The style request also times out after 10 s (`AbortSignal.timeout`).
2. The fallback no longer depends on Mapbox: our relief colours (Mapterhorn) go under the Mapbox pictures. If the pictures load they cover it; if Mapbox can't be reached, the relief shows.
3. Mapbox logo half hidden behind the closed sheet: MapLibre's stylesheet loads after ours and reset `.maplibregl-ctrl-bottom-right` to `bottom: 0`. Fixed with more specificity (`.app …`).
4. Checked with Playwright on a Pixel 7 profile: all of api.mapbox.com refused, and the style served while its tiles fail. Both end on the relief. Credits and logo sit above the sheet when closed. site_check 70/80. No modern-web-guidance guide applies (map fallback and a specificity fix).
