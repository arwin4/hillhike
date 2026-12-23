# Too Flat site backlog

Ranked by expected value per hour of work. Each round takes the top item that is not blocked,
does it on a branch, measures it with the scorecard, and logs the result in `LOG.md`. Re-rank
after every round. Items that need Arwin are marked **ask** and are skipped until answered.

## Done

1. Design pass 1 (22 Dec): working GPX download on the hosted page, routes first on phones.
2. Design pass 2 (22 Dec): the map app as home page, warm palette, Bricolage Grotesque, map
   previews on the loop pages, links to single loops.
3. Round 2 (23 Dec): one map (area pages redirect), relief previews on the app's cards, hill
   area as title, no paved share, a draggable pull tab, direction and start on the map, the
   type-only logo, scorecard v3.
4. Round 3 (23 Dec): the sheet drags to full height with touch and appears on portrait phones
   in "desktop site" mode; desktop panel fits its content; P and train signs for starts; map
   credits clear of their button.
5. Round 3b (23 Dec): the logo redrawn in Anybody (wide, then squashed); the whole sheet drags,
   not just the tab.
6. Round 4 (23 Dec): place search (Photon) beside "Use my location" instead of a button per
   city; the list follows the visible map; length and climbing filters.

7. Rounds 4b–4d (23 Dec): place dropdown with any town and its loops nearby; length bands down
   to 5 km, only those with loops; km/mi switch beside the logo (default by region, remembered);
   "Near me" inside the search box and quiet filters, so the finder is one control plus two.

8. Round 5 (23 Dec): "New loops from here" with the phone search (PR 23's module): streams up to
   5 loops, Stop, an empty-state reason, GPX built in the browser, ?loop=r-… share links.

9. Rounds 6–13 (23 Dec): "Generate your own hikes" as its own short step with an exact start,
   Storybook, tokens and React Aria, Mapterhorn relief and steepness, satellite, grades as four
   bars, Top pick, Your hikes, surface strip, glass, native filter popover, touch hover, whole
   zoom levels for sharp labels. See LOG.md.

## Next rounds (re-ranked 23 Dec evening)

1. Modern web guidance over what was built without it: the glass look, the Top pick card, the
   generate flow and the place search. Fix what the guides flag; log which guide shaped what.
2. Many cities (13 areas now, more coming): cluster the starts at low zoom, lazy card previews
   in a long list, a split index past about 200 KB; dim other hikes while generated ones show.
3. Card previews: some reliefs end short of the hike's box and leave a flat green strip beside
   the picture (Dorking, Haslemere); export a wider relief or crop the preview to it.
4. Where the climbs are (M4, M5): colour the profile by gradient (the profile only: the route on
   the map stays one plain line, Arwin 23 Dec), and link them: pointing at the profile shows a
   dot at that spot on the map.
5. Installable web app: manifest, icons from the logo, offline cache of the index and opened
   hikes.
6. Short loops (5–15 km): check the cards and profile read well at 5 km once they are live.
7. Clean start names in the pipeline itself ("parking near X (parking)" → "X car park").
8. A slow fly-along of the hike in 3D (one tap, stops on touch; off with reduced motion).
9. Print stylesheet for one hike on one A4 page.
10. Last: explore a Rust search core with spare budget. Tell the coordinator instead of starting
    it; it gets its own thread. (Largely overtaken: the phone search is Rust already.)
