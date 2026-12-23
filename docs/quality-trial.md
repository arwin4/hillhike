# Quality score: trial on the Arnhem list (23 Dec 2026)

A trial of `hillhike/quality.py`: how nice a loop is to walk, with steepness and length left
out. Nothing here is on the site. Run it with:

```
python scripts/rank_quality.py site/arnhem-src/routes.js extras.json out.json amerongen-leersum,doorn-austerlitz,mookerheide-plasmolen
```

The last argument lists areas the OpenStreetMap extracts at hand do not cover (Utrecht and
Limburg), so their extras are left out of the score instead of counting as none.

Parts (weights out of 100): nature 30 (ESA WorldCover), views 15, quiet 20, surface 10,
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
4. **Hills.** Views follow hilliness: at weight 25, full marks at 40% of the loop and a 50 m
   drop, the score had rho 0.62 with climbing per km (Arnhem). With a 30 m drop, full marks
   at 10% of the loop and weight 15 it is 0.21 (London 0.43), so easy loops can win; the
   view test above still holds at 30 m. OSM extras correlate too (0.68) but weigh only 5.
5. Every Arnhem loop is 86-100% woods, so nature and quiet hardly separate them here.
6. The list keeps one loop per area per length class, so ranking only means something across
   areas within a length class.

### Short (5–12 km)

| # | Area | km | m/km | Score | Land falls away ≥30 m | Straight ≥500 m | Paved |
|---|---|---|---|---|---|---|---|
| 5 | montferland-eltenberg | 11.8 | 30 | 90.1 | 69% | 21% | 0% |
| 7 | nijmegen-hills-groesbeek | 9.1 | 35 | 89.1 | 90% | 6% | 4% |
| 16 | reichswald-kleve | 10.1 | 29 | 87.7 | 76% | 11% | 5% |
| 17 | amerongen-leersum | 9.7 | 20 | 87.6 | 16% | 8% | 4% |
| 19 | doorn-austerlitz | 9.9 | 17 | 87.2 | 28% | 12% | 5% |
| 21 | hoog-soeren-apeldoorn-west | 8.6 | 17 | 87.2 | 21% | 7% | 5% |
| 18 | oosterbeek-doorwerth | 8.7 | 19 | 84.2 | 59% | 0% | 7% |
| 8 | posbank-veluwezoom | 11.4 | 27 | 83.8 | 76% | 29% | 3% |
| 13 | mookerheide-plasmolen | 10.7 | 27 | 79.1 | 47% | 31% | 9% |

### Medium (12–20 km)

| # | Area | km | m/km | Score | Land falls away ≥30 m | Straight ≥500 m | Paved |
|---|---|---|---|---|---|---|---|
| 1 | posbank-veluwezoom | 19.9 | 29 | 91.8 | 88% | 0% | 2% |
| 20 | doorn-austerlitz | 16.1 | 15 | 88.5 | 30% | 9% | 3% |
| 10 | mookerheide-plasmolen | 18.4 | 22 | 88.1 | 74% | 11% | 4% |
| 11 | oosterbeek-doorwerth | 17.8 | 22 | 85.7 | 37% | 8% | 9% |
| 6 | montferland-eltenberg | 15.4 | 27 | 83.3 | 42% | 8% | 10% |
| 14 | nijmegen-hills-groesbeek | 15.9 | 21 | 80.9 | 77% | 17% | 9% |

### Long (20–30 km)

| # | Area | km | m/km | Score | Land falls away ≥30 m | Straight ≥500 m | Paved |
|---|---|---|---|---|---|---|---|
| 9 | amerongen-leersum | 23.5 | 20 | 86.6 | 50% | 23% | 3% |
| 2 | posbank-veluwezoom | 20.4 | 26 | 86.2 | 84% | 21% | 6% |
| 3 | montferland-eltenberg | 20.2 | 25 | 85.8 | 60% | 33% | 1% |
| 12 | reichswald-kleve | 20.0 | 22 | 81.6 | 66% | 17% | 9% |
| 15 | nijmegen-hills-groesbeek | 29.2 | 17 | 78.5 | 46% | 22% | 7% |
| 4 | reichswald-kleve | 24.9 | 24 | 75.3 | 63% | 56% | 9% |
