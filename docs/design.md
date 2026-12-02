# Union Jurisdiction Lookup Map — Design

*Drafted 2026-12-02*

## Intent

Centennial is a construction contractor in the Quad Cities that bids work on both sides of the river. For a job-site address, staff need to know which union local has jurisdiction for each trade Centennial deals with. Today that means checking several union websites, each with a different kind of map, and some trades publish no map at all. The goal is one **public** web page on the company's Squarespace website: type an address and get the local for each trade. The user changed this on 2026-12-02 from "internal page on TrueNAS"; the information is public, so a public page is fine. The audience is staff plus anyone visiting the site, such as owners, subs and other bidders.

## Goals

- Type an address, or click the map, and see one result row per union:
  - **Operating Engineers (IUOE)**
  - **Laborers (LiUNA)**
  - **Carpenters (UBC)**
  - **Cement Masons (OPCMIA)**
- Each row shows the local number, the local's office and phone, and a confidence label:
  - **Confirmed** — a current published source says so.
  - **Likely** — inferred, or from an old source.
  - **Unknown** — no source found. The row says "call ___" and gives the phone number of the council or local most likely to know.
- Cover all of **Illinois** and all of **Iowa**.
- A **Building / Highway-Heavy** toggle. Some locals' territory differs by agreement type. Default to Building. For unions without separate highway boundaries, both modes show the same answer.
- The data is easy to correct. When someone calls a local and learns the real boundary, they change a row in a CSV file. No code changes, no rebuild.
- Optionally shade one union's territories on the map, to see the boundaries.

## Non-goals

- Other trades, and states other than IL and IA.
- Editing screens, logins or user accounts. Data is fixed by editing the CSV files in GitHub.
- Iowa wage rates. Iowa has no state prevailing wage law.
- Federal Davis-Bacon rates. These are linked, not shown.
- Matching exact township lines where no source gives them. Use county-level or approximate hand-drawn lines and label them Likely.

## Anti-goals

These would make it a failure even if it technically works:

- **Presenting a guess as fact.** Every answer must show its confidence. Gaps say "Unknown — call X", never a made-up local.
- **Hiding overlap.** Where a county is split between locals with no line, or two locals claim it, list all of them and say so.
- **Breaking when outside services change in small ways.** No Google Maps API key, no paid service, nothing that needs an account.

## Constraints

- **Public page, shown on the Squarespace site.**
  - Squarespace can't host the data files properly, so the map is hosted on a free static host and embedded in a Squarespace page with an embed block (iframe). See Hosting.
  - Address lookup and map tiles come from free public services.
  - Expect modest public traffic. Stay within the Census Geocoder, Nominatim and OSM tile usage policies; if traffic grows, switch to a free-tier keyed provider.
- **No backend program needed.** Static files only (HTML/JS/CSV/GeoJSON).
- **Disclaimer required** (the user asked for it):
  - Show it visibly on the page, not only in fine print: a short line under the results plus a full text the visitor can expand.
  - It says the tool is for reference only, may be incomplete or out of date, isn't legal advice or a jurisdiction determination, and that Centennial isn't liable for any use of the results.
  - Visitors should confirm with the union local before bidding or hiring.
  - It names the data date.
  - The builder drafts the wording. The user should have it reviewed by their own counsel; Claude's draft isn't legal advice.
- Must work in current Chrome, Edge and Firefox on office PCs.

## Approaches considered

1. **Static page plus editable data files** *(chosen)*.
   - One HTML/JS page using Leaflet.
   - County boundaries and Local 150 district shapes are stored as GeoJSON.
   - Union assignments are stored in CSV.
   - Cheapest to host: any web server. Easy to correct.
2. **Page with an in-browser editor and a small server.** Anyone could fix the data in the browser. Rejected: it needs a server program, storage and access control, for data that changes a few times a year.
3. **Google My Maps layers.** Rejected:
   - It has no "address → which locals" answer.
   - It lives outside the company network.
   - It can't show confidence.

The user chose 1. The user chose to show both Building and Highway-Heavy with a toggle.

## How it works

### Lookup logic

1. **Geocode** the address to latitude/longitude.
   - Primary: the U.S. Census Geocoder. It's free, needs no key, and is built for U.S. addresses.
   - Fallback: OpenStreetMap Nominatim.
   - If neither can be called from the browser (CORS), the builder picks a workable free option and notes it. Clicking the map always works as a manual fallback.
2. **Find the county** by point-in-polygon against IL + IA county shapes, then show "County, State".
3. **For each union**, given the selected mode (Building or Highway-Heavy):
   - a. If the point falls in a **special-area polygon** for that union and mode, use it:
     - Local 150 districts.
     - Hand-drawn split areas, e.g. Mercer County south of Rt 17 and east of Rt 94.
   - b. Otherwise use the **county assignment rows** for that union, state, county and mode, where the mode is `both` or the selected mode.
   - c. If several rows or polygons match, show all, marked "split/overlap — confirm".
   - d. If nothing matches, show Unknown plus a contact.
4. Show results in a side panel. Put a marker at the address and draw the county outline.

### Data files (in `data/`)

- `counties.geojson`: IL + IA county polygons.
  - Source: Census cartographic boundary file, 1:500k, simplified enough to load fast.
  - Properties: `state`, `county`, `fips`.
- `special_areas.geojson`: polygons with properties `union`, `mode` (`building`/`highway`/`both`), `local`, `confidence`, `note`, `source`. Includes:
  - **Local 150 Districts 1–8**, converted from `https://www.asiplocal150.org/kml/D1.kml` … `D8.kml`. Mode `both`, confidence Confirmed. The local is "150 – District N".
  - **Hand-drawn split areas**, approximate, confidence Likely. See the data table below.
- `assignments.csv`: one row per (union, state, county, mode, local). The columns are:

  | Column | Contents |
  |---|---|
  | `union` | The union |
  | `state` | IL or IA |
  | `county` | County name |
  | `mode` | `building`, `highway` or `both` |
  | `local` | Local number |
  | `confidence` | Confirmed, Likely or Unknown |
  | `note` | Free text |
  | `source` | URL or document the row came from |
  | `as_of` | Date of the source |

  This is the file staff edit.
- `locals.csv`: one row per local, with columns `union`, `local`, `name/city`, `address`, `phone`, `website`. Unknown rows point to a contact in this file.

**Builder's call: make the CSVs survive Excel.** Staff will probably open them in Excel. So:
- Store each `local` value as text with a leading label, like "Local 11 / Area 037", so Excel won't strip zeros.
- Make the loader tolerate a UTF-8 BOM, Windows-1252 text and any reasonable date format.
- Show a visible warning banner for rows it can't parse, instead of silently dropping them.

The page reads these at load time, so editing a file and refreshing the browser is the whole update process. The page footer shows a "Data last updated" date, taken from a value in the data.

### Interface

- **Top bar:** title, address box, Search button, and the Building | Highway-Heavy toggle.
- **Left:** a full-height map of IL + IA, starting centered on the Quad Cities.
- **Right panel:** the resolved address and county, then four union cards. Each card shows:
  - the local
  - the office city and phone
  - a confidence badge
  - a note line, e.g. "Eastern half of Stark is 996"
  - a source link
- **Layer control:** "Shade territories for: [none / IUOE / LiUNA / Carpenters / Cement Masons]". It colors each county or area by local and labels the locals.
- **Disclaimer:**
  - A short line directly under the results: "Reference only. Not a jurisdiction determination. Confirm with the local."
  - A "Full disclaimer" link that expands the complete text described under Constraints.
  - The data-as-of date.
- The confidence labels stay visible publicly, so visitors see what is and isn't confirmed.
- It must work at a normal laptop width. Phone layout is nice to have.

### Hosting (Squarespace embed)

**Approaches considered for hosting:**

1. **Free static host plus a Squarespace embed** *(chosen — Claude's recommendation; the user didn't object)*.
   - The site is hosted on GitHub Pages; Cloudflare Pages is the alternative.
   - Squarespace shows it in an iframe.
   - Data edits happen in GitHub's web editor and go live in about a minute.
2. **Everything pasted into a Squarespace Code Block.** Rejected:
   - It hits code-block size limits with the county shapes.
   - Fixing data means editing code.
   - It needs a Business-tier or higher plan for scripts.
3. **TrueNAS exposed to the internet.** Rejected: it's a security exposure for no gain.

**What gets delivered:**

- A self-contained static folder: `index.html`, `app.js`, `style.css`, `data/`, and a copy of Leaflet.
- The folder is a git repo, ready to push to a GitHub repository and turn on Pages.
- The page must look right inside an iframe of about 1000–1200px width on Squarespace, and stack on phones.
- No headers or settings that block framing.
- A link to open the map full-screen in a new tab.
- The embed snippet for Squarespace, with a recommended height.
- A README covering:
  - setting up GitHub and Pages, step by step for a non-developer
  - adding the embed block in Squarespace
  - editing the CSVs in GitHub's web editor
  - the call list for filling the gaps
- The user creates the GitHub account themselves. Claude doesn't create accounts.

## Data, as researched 2026-12-02

The research downloads live in the session scratchpad and may be cleared. The builder should re-download the sources listed here and keep copies in `sources/` in the project.

### Operating Engineers

- **Illinois:** Local 150 Districts 1–8 from the KML files. Confirmed.
  - Rock Island, Mercer and western Whiteside are in District 8.
  - District 8's eastern edge may cut through Henry and Whiteside. The polygons handle that automatically.
- **Iowa:** District 8 polygon covers Clinton, Scott, Cedar, Muscatine, Louisa, Des Moines and Lee.
  - Building: Confirmed, per NLRB 25-RD-195949.
  - Highway-Heavy: Likely. That agreement names only Scott plus river work, so mark the other six as Likely 150 with the note "highway coverage unverified — may be Local 234".
- **Rest of Iowa (92 counties):** IUOE Local 234, Des Moines, 4880 Hubbell Ave. Likely, because the "92 counties" figure is self-reported and there's no official list.
- **Rest of Illinois:** Local 150 covers only northern Illinois. Central and southern Illinois belong to other IUOE locals, probably 649 (Peoria), 965 (Springfield), 318 (Marion), 520 (Granite City) and possibly 841. **This was not researched yet.**
  - First build task: research those locals' county coverage and add rows plus contacts, applying the same confidence rules.
  - Any county still unresolved shows Unknown with the nearest local's contact.
  - *(Builder's call: research during the build.)*

### Laborers

Sources: midwestlaborers.org Illinois and Iowa maps (SVG text labels). The Iowa map is from Oct 2026.

- **Iowa (Confirmed):**
  - 309 (Rock Island): Clinton, Scott, Muscatine
  - 43 (Cedar Rapids): Howard, Chickasaw, Winneshiek, Allamakee, Fayette, Clayton, Bremer, Black Hawk, Buchanan, Delaware, Dubuque, Benton, Linn, Jones, Jackson, Iowa, Johnson, Cedar, Washington
  - 538 (East Galesburg): Audubon, Guthrie, Cass, Adair, Union, Ringgold, Clarke, Decatur, Lucas, Wayne, Monroe, Appanoose, Mahaska, Wapello, Davis, Keokuk, Jefferson, Van Buren, Henry, Louisa, Des Moines, Lee
  - 1140 (Omaha): Harrison, Shelby, Pottawattamie, Mills, Montgomery, Adams, Fremont, Page, Taylor
  - 177 (Des Moines): all remaining 46 counties
- **Illinois:** 93 of the 102 counties carry labels on the Illinois SVG, all Confirmed.
  - 87 of them show one local.
  - The 6 split counties below are among those 93.
  - The 9 unlabeled counties are exactly the Chicago-area counties listed below, so the map and the "local unknown" rule never conflict.
- **Illinois split counties:**
  - **Stark:** east half 996 (Confirmed text), west half 538 (Likely). Draw an approximate east/west split.
  - **Tazewell:** 165 for the old East Peoria city limits (Likely), 231 for the rest (Likely). Draw an approximate area around East Peoria.
  - **Madison** (44, 218, 338, 397, 670), **St. Clair** (100, 459, 670, 742), **Clinton** (581, 670, 742) and **Bond** (622, 1084): list all locals, marked split, with the note "call Southwestern Illinois Laborers' District Council".
  - The site's "662" is a typo for **622**.
  - Local 670 may be defunct. Keep it listed, with that note.
- **Chicago-area counties** (Cook, DuPage, Lake, Will, Kane, Kendall, McHenry, Grundy, Boone): show "Chicago Laborers' District Council — local unknown", with its locals listed in `locals.csv`.
  - Local 4 covers the Loop and the south/southeast side east of I-94. That's Likely, and only a note.

### Carpenters

All IL and IA now fall under the Mid-America Carpenters Regional Council (MACRC), 12 E. Erie St., Chicago, 312-787-3076.

- **Illinois** (MACRC map, Feb 2025; Confirmed):
  - 4: Rock Island, Henry, Mercer, Henderson; also Iowa's Scott, Muscatine, Louisa
  - 174: Will, Kendall, Grundy, Kankakee, Iroquois, LaSalle, Bureau, Putnam, Marshall, Stark
  - 237: Peoria, Tazewell, Woodford, Knox, Fulton, Mason, McLean, Livingston, Ford, De Witt
  - 243: Champaign, Vermilion, Douglas, Moultrie, Coles, Edgar, Shelby, Cumberland, Clark, Effingham, Jasper, Crawford
  - 250: McHenry, Lake
  - 270: Sangamon, Macon, Logan, Menard, Cass, Morgan, Scott, Christian, Montgomery, Macoupin, Greene, Pike, Adams, Brown, Schuyler, Hancock, McDonough, Warren, Piatt
  - 662: St. Clair, Monroe, Clinton, Washington, Randolph, Perry, Jefferson, Wayne, Franklin, Hamilton, White, Jackson, Williamson, Saline, Gallatin, Union, Johnson, Pope, Hardin, Alexander, Pulaski, Massac
  - 664: Madison, Jersey, Calhoun, Bond, Fayette, Marion, Clay, Richland, Lawrence, Edwards, Wabash
  - 790: Jo Daviess, Stephenson, Carroll, Whiteside, Lee, DeKalb
  - 792: Winnebago, Boone, Ogle
  - 1889: Kane, DuPage
  - **Cook:** Unknown. Locals 1, 10, 13, 58 and 272 are possible; "call MACRC".
- **Iowa:**
  - Scott, Muscatine, Louisa = 4. Confirmed.
  - Likely, with the note "inferred":
    - Linn, Benton, Jones, Tama = 308 (Cedar Rapids)
    - Johnson = 1260 (Iowa City)
    - Dubuque = 678
    - Polk = 106 (Altoona)
    - Woodbury = 948 (Sioux City)
  - All other Iowa counties: Unknown, "call MACRC 312-787-3076".
- Specialty locals are not county-based and are listed in the README only: 54 Pile Drivers, 1693 and 2158 Millwrights, 1185 Flooring, 1027 Mill.

### Cement Masons

- **Illinois:**

  | Counties | Local / Area | Mode | Confidence |
  |---|---|---|---|
  | Cook, DuPage | 502 | | Confirmed |
  | Lake | 11 / 362 | | Confirmed |
  | Will, Grundy | 11 / 161 | | Confirmed |
  | Kane, McHenry, Kendall, DeKalb | 11 / 638 | | Confirmed |
  | Kankakee, Iroquois | 11 / 037 | | Confirmed |
  | LaSalle, Bureau | 11 / 297 | | Confirmed |
  | Putnam | 11 / 858 | | Confirmed |
  | Winnebago, Boone | 11 / 382 | | Confirmed |
  | Jo Daviess, Stephenson, Carroll, Ogle, Whiteside, Lee | 11 / 587 | | Confirmed |
  | Rock Island | 18 / 544 | | Likely (2003 source) |
  | Knox, Warren | 18 / 12 | building | |
  | Knox, Warren | 18 / 206 | highway | |
  | Peoria, Tazewell, Mason | 18 / 12 | | |
  | Logan | 18 / 12 | building | |
  | Logan | 18 / 539 | highway | |
  | McLean, DeWitt, Macon | 18 / 152 | | |
  | Hancock, McDonough, Adams, Brown, Schuyler, Pike, Scott, Cass, Morgan, Menard, Sangamon, Christian | 18 / 539 | | |
  | Champaign, Vermilion, Ford, Piatt, Douglas, Edgar, Coles, Moultrie, Shelby, Cumberland, Clark | 143 / D5 | | |
  | Effingham, Fayette, Jasper, Crawford, Clay, Richland, Lawrence, Marion, Wayne, Edwards, Wabash, Jefferson, Hamilton, White | 143 / D7 | | Likely |
  | Washington | 143 / D8 | | |
  | Madison, St. Clair, Monroe, Clinton, Bond, Calhoun, Greene, Jersey, Macoupin, Montgomery (rest) | 90 | | |

  Rows with no mode listed apply to both modes. Rows with no confidence listed are Confirmed.

- **Illinois split counties.** Draw these as approximate polygons along the named routes, all Likely:
  - **Mercer:**
    - South of Rt 17 and east of Rt 94: 18/12 (building), 18/206 (highway).
    - Rest of the county: 18/544.
  - **Henderson:** north of US 34 is 18/544. South is 18/539 (highway); building is the same, Likely.
  - **Fulton:**
    - Building: 18/12 for the whole county.
    - Highway: 18/12 south of Rt 8 and east of Rt 78. 18/206 north of Rt 9 and west of Rt 78.
  - **Woodford:** north and west of Rt 116 is 18/12. The rest is 18/152.
  - **Montgomery:** the NE part (Nokomis, Ohlman, Wenonah) is 18/539 for highway. The rest is 90.
  - **Marshall:** 18/12, Likely. The east part is uncertain.
  - **Livingston:** 18/152. The NW corner (Streator) is uncertain.
  - **Shelby:** 143/D5, with the note "Local 18 highway agreement claims part".
- **Illinois gaps (Unknown):**
  - Henry, Stark: "call Local 18, Rock Island, (309) 737-0383".
  - Randolph, Perry, Franklin, Jackson, Williamson, Saline, Gallatin, Union, Johnson, Pope, Hardin, Alexander, Pulaski, Massac: Likely 143, with the note "unconfirmed".
- **Iowa:**
  - Scott: 18/544, Likely.
  - Dubuque, Delaware, Allamakee, Clayton, Jackson: show both 11/587 and 538, marked "overlap — both locals claim".
  - Jones: east half 11/587, west half 538. Approximate split.
  - All other Iowa counties: 538, Likely (2021 picture map). Local 21 (Des Moines) appears to have merged into 538.

### Contacts for filling gaps (to `locals.csv` / README)

| Contact | Phone | What they can settle |
|---|---|---|
| MACRC (Carpenters) | 312-787-3076 | Iowa locals, Cook County |
| Carpenters Local 106 | 515-262-8079 | Iowa |
| Carpenters Local 308 | 319-363-0279 | Iowa |
| Carpenters Local 678 | 563-582-8521 | Iowa |
| Carpenters Local 948 | 712-255-1567 | Iowa |
| Carpenters Local 1260 | 319-338-1638 | Iowa |
| Cement Masons Local 18, Rock Island | (309) 737-0383 | Area maps, Henry/Stark |
| Southwestern Illinois Laborers' District Council | | Metro East split |
| Chicago Laborers' District Council | | Chicago-area locals |
| IUOE Local 234 | | Iowa county list |

## Illinois prevailing wage rates (added 2026-12-02)

The user asked: for an Illinois address, also show the current Illinois Department of Labor (IDOL) prevailing wage rates, and keep them updated automatically.

### Source (researched 2026-12-02)

- The index page is https://labor.illinois.gov/laws-rules/conmed/current-prevailing-rates.html. It links one PDF per county, 102 in all.
- The current set is "posted 11/18/2026", for work on or after Nov 17, 2026. The PDFs live in a dated folder: `.../documents/fy27/20261118/<County>.pdf`.
  - The folder changes with each posting, which makes a reliable change signal.
- Each PDF has a rate table with these columns: Trade Title, Rg (region), Type (BLD/HWY/ALL/FLT…), C (class), Base, Foreman, OT multipliers for M-F/Sa/Su/Hol, H/W, Pension, Vac, Trng, Other Ins, Add OT 1.5x owed and Add OT 2.0x owed.
- Below the table are region definitions and class descriptions.
- `pdftotext -raw` gives clean one-row-per-line text.
  - The `-layout` mode separates trade names from their rows, so don't use it.

### Region splits

The Rg column is "All" for most rows. For our four trades, **18 counties split by region**:

| County | Regions |
|---|---|
| Bond | N/S |
| Bureau | E/W |
| Clinton | E/SW |
| DeWitt | N/S |
| Ford | N/S |
| Fulton | NW/SE |
| Henry | E/W |
| Livingston | N/S |
| Madison | N/NE/NW/S/SE |
| Marshall | E/W |
| Moultrie | N/S |
| Ogle | N/S |
| Putnam | E/W |
| St. Clair | E/N/NE/NW/S |
| Stark | E/W |
| Tazewell | NW/SE |
| Whiteside | E/W |
| Woodford | NE/NW/SE |

Other trades split in more counties.

The definitions come in three styles. Each is handled differently:

1. **By townships** (e.g. "Townships of Linn, Clayton, Minonk…"). Use **Census county subdivision (township) polygons** for IL. These are exact: Confirmed.
2. **By roads, lines or towns** (e.g. Henry operating engineers: "eastern half of the county divided by highway 82 excluding Geneseo"; Woodford cement masons: "West of Rt. 116 and 116A"; Whiteside: "fifth sectional line east of Morrison"). Hand-draw approximate polygons from the text, labeled **Approximate**.
3. **By long surveyor-style descriptions** (Madison and Bond laborers, "Line 1: Commencing at the Northwest Corner…"). Trace approximately if practical; otherwise don't pick a region.

**What the page does in a split county:**
- If the address falls clearly inside a region polygon, show that region's rate. Label it Confirmed (township-based) or Approximate (drawn).
- If the address is within about 1 mile of a drawn boundary, or no polygon exists for that region, show **every region's rate side by side** with the note "this county is split — check which applies."
- **Always show the PDF's region definition text** under the rate, plus a link to the county PDF, so people can verify.

Region polygons live in `data/wage_regions.geojson`, with properties `county`, `trade` (or a trade group), `region`, `method` (township/drawn), `confidence` and `definition_text`.

### What's shown

- **On each union card** (IL addresses only): the matching IDOL trade rates for the selected mode.
  - Building shows BLD and ALL rows; Highway-Heavy shows HWY and ALL rows.
  - Show every class (e.g. Operating Engineer classes 1–10, Laborer classes), with base, foreman, fringe breakdown and total package.
  - Class descriptions go in an expandable section.
- **Below the cards** *(Claude's call)*: an expandable "All trades in this county" table and a link to the county PDF.
- **For Iowa addresses** *(Claude's call)*: "Iowa has no state prevailing wage law. Federally funded (Davis-Bacon) projects use federal wage determinations on SAM.gov", with a link.
- The posting date and effective date are shown prominently ("Rates posted 11/18/2026, effective for work on or after 11/17/2026").
- The disclaimer is extended to cover wage rates. IDOL's PDF is the authoritative source, and contractors must use the rates in their contract and the official schedule.

### Keeping rates current (automatic)

A **GitHub Actions scheduled workflow** in the same repository runs **daily** *(Claude's call: cheap and catches mid-month revisions)*. It:

1. Fetches the IDOL index page and reads the PDF links and posting folder.
2. If anything changed (new folder, or a different PDF hash), downloads all 102 PDFs, extracts with `pdftotext -raw`, and parses them to `data/il_rates.json`. The parsed data covers posting date, county, trade, region, type, class, all money columns and the region definition text.
3. **Validates before publishing.** All 102 counties must be present. Each county must have its usual trades and plausible numbers: base > 0, and nothing missing compared with the last posting. If validation fails, it doesn't publish, the live site keeps the previous rates, and a GitHub Issue is opened.
   - When the last successful update is older than the newest IDOL posting, the page shows a banner: "IDOL posted newer rates on X — see the county PDF."
4. Commits the new `il_rates.json`. GitHub Pages republishes automatically.
5. **Watches for region changes.** If any county's region definition text changed, it opens a GitHub Issue naming the counties ("region boundaries changed — review polygons"). Until someone marks them reviewed, the page shows all regions side by side for those counties. GitHub emails the repository owner when an Issue opens.
6. Archives each posting's parsed JSON under `data/archive/<date>.json` for history.

Notes:
- GitHub pauses scheduled workflows after 60 days without repository activity. Daily runs that find no change don't commit, so add a small monthly keep-alive commit or a check-in that resets the timer.
- The parser must handle the Rg/Type/C column variations seen: C blank or a number, Foreman blank, Other Ins blank.

## Left to the builder

- Exact geocoder and its fallback, map tile provider, and file layout.
- How rough the hand-drawn split polygons are. Within a few miles of the named route is fine, as long as they're labeled Likely.
- Colors and styling.
- How the territory shading labels locals.
- Testing approach. At minimum, spot-check addresses in Moline, Davenport, Galesburg, Peoria, East Peoria, Edwardsville, Dubuque, Des Moines, Chicago and Champaign against the tables above.
