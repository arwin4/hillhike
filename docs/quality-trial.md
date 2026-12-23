# Quality score: trial on the Arnhem list (23 Dec 2026)

A trial of `hillhike/quality.py`: how nice a loop is to walk, with steepness and length left
out. Nothing here is on the site. Run it with:

```
python scripts/rank_quality.py site/arnhem-src/routes.js extras.json out.json amerongen-leersum,doorn-austerlitz,mookerheide-plasmolen
```

The last argument lists areas the OpenStreetMap extracts at hand do not cover (Utrecht and
Limburg), so their extras are left out of the score instead of counting as none.

Parts (weights out of 100): nature 25 (ESA WorldCover), views 25, quiet 15, surface 10,
no doubling back 10, winding 10 (straight stretches of 500 m+ within 15 m of their chord count
against, half as much where there is a view), OSM extras 5 (capped).

## Checks

1. **Line of sight failed.** The first views part counted directions with ground visible
   1.5 km out over the Copernicus 30 m surface model. Mapped OSM viewpoints scored *lower*
   than random points (Arnhem: 11% vs 32% with a long view; London 4% vs 20%), and around
   London it did not track ScenicOrNot ratings (rho -0.07 over 3,000 rated photos). It found
   flat open fields, and at 30 m the trees beside a real viewpoint block it.
2. **Land falling away works.** The views part is now the share of the loop where the median
   surface 0.8-3 km out, in the lowest direction, lies at least 50 m below the walker.
   Viewpoints vs random points with a 30 m drop: Arnhem 34% vs 8%, London 72% vs 36%.
   ScenicOrNot ratings outside built-up land rise with it: 3.80 (under 30 m), 3.96 (30-60 m),
   4.13 (over 60 m).
3. **ScenicOrNot** (ODbL, votes.tsv from scenicornot.datasciencelab.co.uk, photos rated to
   Feb 2015) also confirms the land-cover parts: built-up land around a photo rho -0.42,
   nature +0.24; ratings 2.48 in the least natural to 4.03 in the most natural quarter.
   Per loop (13 London loops with 5+ rated photos) the sample is too small to say anything.
4. **Caveat:** views follow hilliness (rho 0.71 with climbing per km over the Arnhem list),
   so the score leans to hillier loops even though climbing is not in it.
5. Every Arnhem loop is 86-100% woods, so nature and quiet hardly separate them here.
6. The list keeps one loop per area per length class, so ranking only means something across
   areas within a length class.

### Short (5–12 km)

| # | Area | km | Score | Land falls away ≥50 m | Straight ≥500 m | Paved | Extras |
|---|---|---|---|---|---|---|---|
| 7 | nijmegen-hills-groesbeek | 9.1 | 89.8 | 54% | 6% | 4% | archaeological site, peak, viewpoint |
| 16 | reichswald-kleve | 10.1 | 88.3 | 53% | 11% | 5% | peak, viewpoint |
| 5 | montferland-eltenberg | 11.8 | 79.4 | 24% | 21% | 0% | archaeological site, peak, viewpoint |
| 8 | posbank-veluwezoom | 11.4 | 78.9 | 34% | 29% | 3% | peak, viewpoint |
| 18 | oosterbeek-doorwerth | 8.7 | 72.2 | 18% | 0% | 7% | peak |
| 17 | amerongen-leersum | 9.7 | 62.5 | 0% | 8% | 4% | not checked |
| 21 | hoog-soeren-apeldoorn-west | 8.6 | 62.4 | 0% | 7% | 5% | archaeological site, peak, viewpoint |
| 19 | doorn-austerlitz | 9.9 | 61.1 | 0% | 12% | 5% | not checked |
| 13 | mookerheide-plasmolen | 10.7 | 56.2 | 7% | 31% | 9% | not checked |

### Medium (12–20 km)

| # | Area | km | Score | Land falls away ≥50 m | Straight ≥500 m | Paved | Extras |
|---|---|---|---|---|---|---|---|
| 1 | posbank-veluwezoom | 19.9 | 92.9 | 45% | 0% | 2% | ruins, viewpoint |
| 14 | nijmegen-hills-groesbeek | 15.9 | 78.4 | 35% | 17% | 9% | peak |
| 10 | mookerheide-plasmolen | 18.4 | 78.3 | 24% | 11% | 4% | not checked |
| 6 | montferland-eltenberg | 15.4 | 67.6 | 13% | 8% | 10% | archaeological site, lookout tower, peak, viewpoint |
| 20 | doorn-austerlitz | 16.1 | 63.1 | 0% | 9% | 3% | not checked |
| 11 | oosterbeek-doorwerth | 17.8 | 62.3 | 2% | 8% | 9% | archaeological site, peak, viewpoint |

### Long (20–30 km)

| # | Area | km | Score | Land falls away ≥50 m | Straight ≥500 m | Paved | Extras |
|---|---|---|---|---|---|---|---|
| 2 | posbank-veluwezoom | 20.4 | 83.8 | 36% | 21% | 6% | peak, viewpoint |
| 3 | montferland-eltenberg | 20.2 | 73.2 | 21% | 33% | 1% | lookout tower, peak, viewpoint |
| 12 | reichswald-kleve | 20.0 | 72.3 | 24% | 17% | 9% | archaeological site, lookout tower, peak, viewpoint |
| 9 | amerongen-leersum | 23.5 | 67.0 | 11% | 23% | 3% | not checked |
| 4 | reichswald-kleve | 24.9 | 59.4 | 12% | 56% | 9% | archaeological site, peak, viewpoint |
| 15 | nijmegen-hills-groesbeek | 29.2 | 59.2 | 9% | 22% | 7% | archaeological site |
