# GPCSA jurisdiction maps (added 2026-12-04)

Source: https://gpcsa.org/labor/ (Greater Peoria Contractors & Suppliers Association). The site has 16 statewide Illinois maps, each a colored county map with local numbers printed on it. The maps are undated. Downloaded copies are in `sources/gpcsa/`.

## How they were read

`tools/gpcsa.py` does the reading:

1. **Line the image up with the real counties.** The map's outline is matched to the Census county shapes (98% overlap).
2. **Find each local's area.** It looks for connected areas of one color, treating thin county lines and text as see-through.
3. **Name each area.** It uses the local number printed on it. The anchors are in `tools/gpcsa_maps.json`: a county the area mostly covers, or a pixel position.
4. **Decide each county.**
   - If one local covers at least 90% of a county, that county gets a plain row in `assignments.csv`.
   - If a county is split between locals, it gets drawn areas built from about 1 km grid cells. They're saved to `sources/gpcsa/areas.geojson` and merged into `special_areas.geojson` by `tools/splits.py`.

Everything read from these maps is marked **Likely**, with the map image as its source.

To re-run after editing the anchors:

```
python -m tools.gpcsa
python -m tools.splits
```

## Maps used (Illinois only; Iowa still shows "No information yet")

| Map | Applied to | Locals on the map |
|---|---|---|
| Boilermakers | Boilermaker | 1, 60, 363 |
| Bricklayers | Brick Mason, Stone Mason, Tuckpointer | DC 1, 6, 8 |
| Electricians | Electrician | 16, 34, 117, 134, 145, 146, 150, 176, 193, 197, 309, 364, 461, 538, 601, 649, 701, 702, 704, 725 |
| Elevator Constructors | Elevator Constructor | 2, 3, 33, 34, 55, 132 |
| Heat & Frost Insulators | Heat/Frost Insulator | 1, 17, 18, 19, 37, 81 |
| Iron Workers | Iron Worker | Chicago region (no number shown), 22, 46, 103, 111, 112, 380, 392, 444, 577, 782 |
| Millwrights | Millwright | 716, 1693, 2158 |
| Painters / Glaziers | Painter, Glazier | DC 30 (Zones A, B, C), 14, 58, 81, 91 |
| Roofers | Roofer | 2, 11, 32, 69, 92, 97, 106, 112, 150 |
| SMART | Sheet Metal Worker | 1, 20, 73, 91, 218, 219, 265, 268 |
| Teamsters | Truck Driver | 25, 26, 50, 215, 236, 279, 371, 525, 627, 722, 916 |
| "United Association / Sprinklerfitters" | Plumber, Pipefitter | 23, 25, 99, 101, 136, 137 (East/West), 149, 157, 160, 353/63, 360, 439, 551, 553, 597/130, 653 |

**Notes on specific maps:**
- The map titled "Sprinklerfitters" shows UA plumbers' and pipefitters' locals. Sprinkler fitters (statewide Local 669, Chicago 281) aren't on it, so Sprinkler Fitter still has no union data.
- On the plumbers' map, Locals 360 and 439 are the same pink and touch. Monroe County is assigned to 360 by county.
- Iron Workers' northeast area is labeled only "Chicago Region".

## Not applied: maps for the four unions that already have newer data

These maps were compared, not loaded. The existing data comes from the unions' own 2026 rate sheets and maps.

- **Carpenters:** matches the existing data (it's the same council map).
- **Operating Engineers:** matches (Local 150 districts and 649/965/841/520/318).
- **Cement Masons:** the GPCSA map has no Area 158. It shows Henry, Stark, eastern Marshall, northern Livingston and NE Woodford as Area 12 / Area 297. Local 18's 2026 Area 158 rate sheet puts them in Area 158, so the rate sheet was kept.
- **Laborers** (differences worth a phone call):
  - **Monroe:** the GPCSA map says Local **196**; the Midwest Laborers map says **459**.
  - **Bond:** the GPCSA map shows all of Bond as **1084**; the Midwest map lists 622 and 1084.
  - **Stark:** the GPCSA map shows all of Stark as **996**; Local 538's 2026 sheet says the west half is 538.
  - **Madison and St. Clair:** mostly unlabeled on the GPCSA map, so it can't settle those splits.

## Great Plains Laborers District Council: Iowa map (checked 2026-12-04)

Source: https://greatplainslaborers.org/our-local-unions/local-by-state/ (image dated Sept 2026, copy in `sources/greatplains/`).

All 99 Iowa counties match the Iowa Laborers data already on the site (from the Midwest Region map, Oct 2026):

| Local | Counties |
|---|---|
| 177 | 46 counties |
| 43 | 19 counties |
| 538 | 22 counties |
| 1140 | 9 counties |
| 309 | Clinton, Muscatine, Scott |

The Iowa rows now note this second source.

## Local 18 / Local 11 hand-marked jurisdiction maps (provided 2026-12-04)

There are three scanned pages, copied to `sources/opcmia18/`:

1. **Local 18 Areas 26 & 544, eastern Iowa and the Quad Cities.**
   - Yellow is plastering, a red check is highway cement masons, a blue check is building cement masons, and a green highlight means "dual claimed with 538".
2. **Local 11 area map.** Areas 037, 161, 297, 362, 382, 587 (including Iowa: Dubuque, Delaware, Allamakee, Clayton, Jackson and eastern Jones), 638 and 858.
3. **All of Local 18's territory.** Each county is marked P (plasterers), B (building cement masons) and/or H (highway cement masons).

**What changed:**
- **Plasterer now has union data:** Local 18 in the 30 Illinois and 21 Iowa counties marked P (Likely).
  - Nine Iowa counties are marked dual claimed with Local 538, and they list both locals: Cedar, Muscatine, Washington, Keokuk, Monroe, Wapello, Jefferson, Davis and Van Buren.
  - Plasterers outside Local 18's territory still show "No information yet".
- **Cement mason building rows in Cedar, Muscatine and Washington counties (Iowa)** now note that they're dual claimed with Local 538.

**Confirmed as already on the site:**
- the Area 544 building and highway counties
- Clinton and Keokuk as cement masons Local 538
- Montgomery IL highway-only
- the Henderson building work by Local 18
- every Local 11 area
