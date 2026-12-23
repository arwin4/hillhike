# Quality score: trial on the Arnhem list (23 Dec 2026)

A trial of `hillhike/quality.py`: how nice a loop is to walk, with steepness and length left
out. Nothing here is on the site. Run it with:

```
python scripts/rank_quality.py site/arnhem-src/routes.js extras.json out.json amerongen-leersum,doorn-austerlitz,mookerheide-plasmolen
```

The last argument lists areas the OpenStreetMap extracts at hand do not cover (Utrecht and
Limburg), so their extras are left out of the score instead of counting as none.

Parts (weights out of 100): nature 30 (ESA WorldCover), views 25 (line of sight over the
Copernicus 30 m surface model, half for long views, half for looking down over lower land),
quiet 15, surface 10, no doubling back 15, OSM extras 5 (capped).

Findings:
1. Every Arnhem loop is 86–100% woods, so nature and quiet hardly separate them here; views,
   tarmac and extras do. WorldCover reads most Veluwe heath as trees or grass.
2. The view spots found match known ones: Westerbouwing, Eltenberg, Duivelsberg/Wylerberg,
   Mookerheide over the Maas.
3. The list keeps one loop per area per length class, so "best in its area at this length"
   is always the only one; ranking is only useful across areas within a length class.

### Short (5–12 km)

| # | Area | km | Score | Views (km long / km overlooking) | Paved | Extras |
|---|---|---|---|---|---|---|
| 13 | mookerheide-plasmolen | 10.7 | 75.7 | 0.8 / 0.2 | 9% | not checked |
| 5 | montferland-eltenberg | 11.8 | 68.9 | 0.0 / 0.0 | 0% | archaeological site, peak, viewpoint |
| 7 | nijmegen-hills-groesbeek | 9.1 | 66.3 | 0.1 / 0.0 | 4% | archaeological site, peak, viewpoint |
| 17 | amerongen-leersum | 9.7 | 65.2 | 0.1 / 0.0 | 4% | not checked |
| 8 | posbank-veluwezoom | 11.4 | 64.9 | 0.0 / 0.0 | 3% | peak, viewpoint |
| 16 | reichswald-kleve | 10.1 | 64.1 | 0.0 / 0.0 | 5% | peak, viewpoint |
| 19 | doorn-austerlitz | 9.9 | 63.7 | 0.0 / 0.0 | 5% | not checked |
| 21 | hoog-soeren-apeldoorn-west | 8.6 | 63.3 | 0.0 / 0.0 | 5% | archaeological site, peak, viewpoint |
| 18 | oosterbeek-doorwerth | 8.7 | 59.2 | 0.0 / 0.0 | 7% | peak |

### Medium (12–20 km)

| # | Area | km | Score | Views (km long / km overlooking) | Paved | Extras |
|---|---|---|---|---|---|---|
| 10 | mookerheide-plasmolen | 18.4 | 89.9 | 1.3 / 1.2 | 4% | not checked |
| 6 | montferland-eltenberg | 15.4 | 85.6 | 1.0 / 0.9 | 10% | archaeological site, lookout tower, peak, viewpoint |
| 11 | oosterbeek-doorwerth | 17.8 | 81.0 | 0.7 / 0.4 | 9% | archaeological site, peak, viewpoint |
| 12 | reichswald-kleve | 20.0 | 76.2 | 0.7 / 0.3 | 9% | archaeological site, lookout tower, peak, viewpoint |
| 1 | posbank-veluwezoom | 19.9 | 71.8 | 0.4 / 0.0 | 2% | ruins, viewpoint |
| 20 | doorn-austerlitz | 16.1 | 65.0 | 0.0 / 0.0 | 3% | not checked |
| 14 | nijmegen-hills-groesbeek | 15.9 | 59.0 | 0.0 / 0.0 | 9% | peak |

### Long (20–30 km)

| # | Area | km | Score | Views (km long / km overlooking) | Paved | Extras |
|---|---|---|---|---|---|---|
| 15 | nijmegen-hills-groesbeek | 29.2 | 83.5 | 2.0 / 0.5 | 7% | archaeological site |
| 2 | posbank-veluwezoom | 20.4 | 81.1 | 0.5 / 0.4 | 6% | peak, viewpoint |
| 4 | reichswald-kleve | 24.9 | 78.1 | 0.6 / 0.4 | 9% | archaeological site, peak, viewpoint |
| 3 | montferland-eltenberg | 20.2 | 70.2 | 0.2 / 0.0 | 1% | lookout tower, peak, viewpoint |
| 9 | amerongen-leersum | 23.5 | 68.8 | 0.1 / 0.1 | 3% | not checked |
