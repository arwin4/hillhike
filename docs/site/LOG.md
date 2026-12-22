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
