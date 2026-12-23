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

## Next rounds

0. Parked by Arwin (23 Dec): choose an exact starting point for new loops (drop a pin). Don't build yet.
1. Many cities, the rest: cluster the starts at low zoom, lazy card previews in a long list, a
   split index past about 200 KB. With loops made on the phone, the map gets busy near popular
   spots: dim the other loops while new ones are shown, and give made loops a relief preview.
2. Card previews: some reliefs end short of the loop's box and leave a flat green strip
   (Haslemere); export a wider relief or crop the preview to it.
3. Where the climbs are (M4, M5, M6): colour the profile by gradient, mark the steep stretches
   on the map in the same colours, and link the two (hovering or dragging along the profile
   moves a marker along the loop).
4. What the ground is like (M6): woods, open hillside and the few tarmac bits along the loop,
   from the OSM land cover the pipeline already has.
5. A slow fly-along of the loop in 3D (one tap, stops on touch; off with reduced motion).
6. Short loops (5–15 km, Arwin 23 Dec): the length filter already shows the short bands once
   such loops exist; check the cards and the profile read well at 5 km.
7. Clean start names in the pipeline itself ("parking near X (parking)" → "X car park").
8. Installable web app: manifest, icons, offline cache of the index and opened loops.
9. Logo size and weight on phones; an app icon from the favicon for the installable app.
10. Print stylesheet for one loop on one A4 page.
11. Rebuild Arnhem on the site (needs the "Build Arnhem loops" workflow output committed).
12. Two looks side by side, switchable, only if both are vetted and both look great.
13. Last: explore a Rust search core with spare budget. Tell the coordinator instead of starting
    it; it gets its own thread.
