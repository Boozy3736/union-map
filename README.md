# Union Jurisdiction Lookup

This is a public web page. Type an Illinois or Iowa job-site address, or click the map, to see:

- **Which union local covers that spot** for the Operating Engineers (IUOE), Laborers (LiUNA), Carpenters (UBC) and Cement Masons (OPCMIA). Each answer carries a confidence label:
  - **Confirmed**: a current published source says so.
  - **Likely**: inferred, or from an old source.
  - **Unknown**: no source found. The page says who to call.
- **The current Illinois prevailing wage rates** for those trades, from the Illinois Department of Labor (IDOL). Every class is shown, with fringes and the total package. There's also a table of all trades in the county.

- **Davis-Bacon (federal) rates** from the general wage determinations on SAM.gov, for both states. A second toggle, **IL prevailing / Davis-Bacon**, picks which rates show. Illinois addresses start on IL prevailing; Iowa addresses (no state prevailing wage law) start on Davis-Bacon.

A **Building / Highway-Heavy** toggle switches both the union answer and the rates.

> **Disclaimer.** The page text is a draft written for you, and it is not legal advice. **Have your attorney review the wording** in `site/index.html` (search for `disc-full`) before relying on it.

---

## Unions and trades on the page

`site/data/unions.json` has one entry per menu item.

- **The four unions with local-union data** (Operating Engineers, Laborers, Carpenters, Cement Masons) each show only their main IDOL trade. They're marked `"default": true`, so they're what the page shows until a visitor picks something else.
- **16 more trades have Illinois union data read from the GPCSA jurisdiction maps** (https://gpcsa.org/labor/). They're all marked Likely:
  - Electrician, Plumber, Pipefitter, Iron Worker, Millwright
  - Painter, Glazier, Roofer, Sheet Metal Worker
  - Truck Driver, Boilermaker, Elevator Constructor, Heat/Frost Insulator
  - Brick Mason, Stone Mason, Tuckpointer

  See [`docs/research/gpcsa-maps.md`](docs/research/gpcsa-maps.md). Iowa addresses show "No information yet" for these.
- **Every other trade on the IDOL schedules** is its own entry (e.g. Plasterer, Laborer Skilled), marked `"jurisdiction": false`. Its card shows the Illinois wages and says local-union information isn't available yet. These are listed under **IL wages only (other trades)** in the Unions menu.
- **"Other trades"** (`"idol_catch_all": true`) isn't in the menu. Its card only appears if IDOL adds a trade title that isn't in `unions.json` yet, so a new title never goes missing.

## Adding another union

The unions the site covers are listed in **`site/data/unions.json`**. The picker, cards, shading menu, data checker and daily rate reader all read this one file.

1. Add an entry to `site/data/unions.json`:

   ```json
   {
     "key": "IBEW",
     "name": "Electricians",
     "full_name": "International Brotherhood of Electrical Workers",
     "idol_trade": "ELECTRICIAN",
     "idol_definition_keyword": "ELECTRIC",
     "all_counties": false,
     "idol_required": false
   }
   ```

   | Field | What it does |
   |---|---|
   | `key` | Short code used in `assignments.csv`, `locals.csv` and links (`?unions=IBEW`) |
   | `name` | What visitors see |
   | `idol_trades` | The IDOL trade title this entry shows, exactly as IDOL prints it (e.g. `["PLUMBER"]`). The checker expects one title per entry; it allows a list, but keep one per entry. |
   | `default` | `true` to show it when a visitor hasn't picked anything yet |
   | `jurisdiction` | `false` until you've added the union's county rows; the card then says local-union information isn't available yet. |
   | `idol_definition_keyword` | A word that appears in that trade's region descriptions in the IDOL PDFs (e.g. `ELECTRIC` matches "ELECTRICIANS (EAST)") |
   | `all_counties` | `true` makes the data checker require a row for every IL and IA county. Leave it `false` while you're filling it in; counties without rows show "No information yet". |
   | `idol_required` | `true` makes the daily rate check refuse to publish if a county schedule is missing this trade. Leave it `false` for new unions. |

2. Add county rows to `site/data/assignments.csv` (`union` = your key) and the locals to `site/data/locals.csv`, the same way as for the existing unions.
3. Optional: partial-county splits go in `tools/split_specs.json` (then run `python -m tools.splits`).

Commit, and the union shows up in the **Unions** menu at the top of the page.

## The Unions menu

Visitors pick which unions to show from the **Unions** menu at the top. Their choice is remembered in their browser and added to the page link, so a link like `…/union-map/?unions=LIUNA,OPCMIA` opens with just Laborers and Cement Masons.

## Embedding it in Squarespace

1. Edit the Squarespace page and click **Add Block**, then **Code**.
2. Paste the contents of [`docs/squarespace-embed.html`](docs/squarespace-embed.html).
3. Turn **Display Source** off, then save.

**Width:** Squarespace keeps blocks inside the page's content column, usually about 900–1000 px wide. The snippet's wrapper breaks out of that column so the map spans the full browser width, minus 10 px each side, up to 1,800 px. It's about 90% of the window tall.

If your template clips it, so it still looks column-width:
- Stretch the Code block to the full width of the section grid, and set the section to full width in its Format settings.
- The page also rearranges itself for narrow frames, with the map on top and full-width cards below.

If your plan says scripts aren't allowed in Code blocks, use an **Embed** block with the same snippet.

## How the data is organized (`site/data/`)

| File | What it is | Who changes it |
|---|---|---|
| `assignments.csv` | One row per union, county and mode, giving the local | **You** (hand-edited) |
| `locals.csv` | Office city, address, phone and website for each local, plus the "who to call" contacts | **You** |
| `counties.geojson`, `il_townships.geojson` | Census county and township outlines | Generated (`python -m tools.geo_build`) |
| `special_areas.geojson` | Local 150's 8 districts, plus partial-county splits (e.g. east half of Stark = LiUNA 996) | Generated from `tools/split_specs.json` (`python -m tools.splits`) |
| `wage_regions.geojson` | Drawn IDOL wage-region lines for split counties | Generated from `tools/split_specs.json` |
| `shade_remainders.geojson` | Map-shading helper | Generated |
| `il_rates.json`, `rates/<County>.json`, `rates_status.json` | IDOL rates | **Updated automatically every day** |

**Rule of thumb:** a drawn area (a Local 150 district or a split polygon) beats the county row. Counties a drawn area covers completely — the Local 150 counties, and Operating Engineers *highway* work in Cedar, Clinton, Muscatine, Louisa, Des Moines and Lee counties, Iowa — are changed in `tools/split_specs.json` (then `python -m tools.splits`), not in the CSV. The validator rejects a CSV row there, since it would have no effect. Where several rows match, the page lists all of them as "split/overlap — confirm".

### Fixing a county (most common edit)

1. On GitHub, open `site/data/assignments.csv` and click the pencil (Edit).
2. Find the row by union and county, and change these fields:
   - `local`: written like `Local 309`, or `Local 11 / Area 587`.
   - `confidence`: `Confirmed`, `Likely` or `Unknown`.
   - `note`: free text.
   - `source`: a URL or document.
   - `as_of`: the date.
3. Leave `mode` as `both` unless building and highway work go to different locals. In that case, make two rows: one with mode `building` and one with mode `highway`.
4. For an `Unknown` row, put the name of a row in `locals.csv` in the `contact` column, so the page can say who to call.
5. If the local is new, add it to `locals.csv` too. The automatic check will flag a local that's missing there.
6. Commit. The site updates in about a minute.

**Excel works**, but save as **CSV UTF-8**. Keep the `Local 11 / Area 037` style so Excel doesn't strip zeros. If a row can't be read, the page shows a yellow banner naming the line, and keeps working with the rest.

To check your edits on a computer with Python: `python -m tools.validate_data` prints `OK` or lists the problems.

## How the daily rate update works

`.github/workflows/idol-rates.yml` runs **every day at about 5–6 AM Central**. It does the following:

1. Reads IDOL's list of the 102 county PDFs.
2. Downloads them, and stops if nothing has changed.
3. If something changed, it reads every PDF and checks the result:
   - all 102 counties are present
   - all four trades are in each county
   - no zero rates
4. **If the check fails**, nothing is published. The site keeps the previous rates and shows a banner that newer rates exist on IDOL's site. A GitHub **Issue** is opened, and GitHub emails you.
5. **If the check passes**, it publishes the new rates and keeps a full copy in `archive/idol/`.
6. **If IDOL changed the wording of a county's region split** (e.g. "east of Route 26"), it opens an Issue. Until someone redraws that county's line in `tools/split_specs.json` and runs `python -m tools.splits`, the page shows every region's rate for that county instead of guessing.

You can run it by hand under **Actions → IL prevailing wage rates → Run workflow**.

### Davis-Bacon

The same daily run also runs `python -m tools.sam.update`, which:

1. Searches SAM.gov for the active Illinois and Iowa general wage determinations (no API key needed). Residential-only determinations are skipped.
2. Downloads only determinations whose modification number changed, and reads them with `tools/sam/parse.py`.
3. Checks that every county has a Building and a Heavy/Highway determination and that every changed document read correctly. **If not, nothing is published** and the problem goes into the GitHub Issue.
4. Writes `site/data/db/index.json` (which determinations cover each county) and one `site/data/db/<number>.json` per determination.

Mode mapping: **Building** shows Building determinations; **Highway / Heavy** shows both Highway and Heavy. Where a county has more than one (e.g. a separate landscaping or dredging determination), each is shown with its scope note and a link to SAM.gov.

Which federal classifications appear on a union's card is set by that union's `db_match` list in `site/data/unions.json` (regular expressions matched against the classification title, e.g. `^CARPENTERS?`). Classifications naming specific counties ("CARPENTER (HENRY AND ROCK ISLAND COUNTIES)") only show for those counties. Every classification is in the "All Davis-Bacon classifications" table below the cards.

On a federally funded job, the wage determination and modification **in the bid documents** controls; the page shows the current one.

## Known gaps: who to call

A phone call clears up most of these. Fix the CSV afterwards.

| Gap | Call |
|---|---|
| Carpenters: Iowa counties outside Local 4 (Scott, Muscatine, north Louisa), 308 (Benton, Jones, Linn, Tama) and 1260 (Cedar, Iowa, Johnson); Iowa highway work outside Scott County; DeKalb County and Lee County east of Brooklyn Rd building work; the Local 790/792 building split in Ogle County; how Cook County is split among Locals 1, 10, 13, 58 and 272 | Mid-America Carpenters Regional Council, 312-787-3076. Iowa locals: 106 (515-262-8079), 308 (319-363-0279), 678 (563-582-8521), 948 (712-255-1567), 1260 (319-338-1638) |
| Cement Masons: Henderson County **building** work (not in Area 544's building agreement; assumed Area 539); highway work in Cedar, Louisa, Muscatine and Washington counties IA (assumed Local 538); the southern parts of Livingston and Woodford counties (assumed Area 152) | Local 18, (309) 737-0383 |
| Cement Masons: Dubuque, Jackson, Clayton, Allamakee and Delaware counties IA are claimed by both Local 11 and Local 538 | Local 538 (Des Moines office, 1224 E. Diehl Ave) and Local 11 |
| Operating Engineers: highway work in Cedar, Clinton, Muscatine, Louisa, Des Moines and Lee counties IA (Local 150 or 234?) | Local 150 (Quad Cities) / Local 234 (Des Moines) |
| Operating Engineers: official Iowa county list | Local 234, 4880 Hubbell Ave, Des Moines |
| Laborers: how Madison, St. Clair, Clinton and Bond counties are split; whether Local 670 still exists | Southwestern Illinois Laborers' District Council |
| Laborers: which local covers which Chicago-area county | Chicago Laborers' District Council |
| Cement Masons: the far southern Illinois counties (assumed Local 143) | Local 143, Champaign |

The research notes and sources are in `docs/design.md` and `docs/research/`.

## Address search

Address search uses **OpenStreetMap's Nominatim** service. It's free and needs no key, but it's meant for light use (about 1 search per second). The U.S. Census geocoder can't be used because it blocks requests from web pages. If the page gets heavy traffic and searches start failing ("Address search is unavailable right now"), switch `site/js/geocode.js` to a keyed provider. Clicking the map always works.

## For developers

```
py -3 -m venv .venv && .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m pytest              # data/build tests
.venv\Scripts\python tools\devserver.py     # preview at http://127.0.0.1:8765, tests at /tests.html
```

- `tools/geo_build.py` builds the Census shapes.
- `tools/kml150.py` reads the Local 150 districts.
- `tools/splits.py` + `tools/split_specs.json` build the split polygons.
- `tools/idol/parse.py` + `tools/idol/update.py` handle the IDOL rates.
- `tools/validate_data.py` checks the CSVs.
- `tools/seed_assignments.py` is the one-time seed of the CSVs and refuses to overwrite them.
- If you change `parse.py` output, bump `PARSER_VERSION` in `update.py` so the next run re-reads every PDF.
