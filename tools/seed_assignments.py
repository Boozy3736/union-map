"""ONE-TIME seed of site/data/assignments.csv and locals.csv from the 2026-12-02 research
(docs/design.md). After seeding, the CSVs are the source of truth and are edited by hand.
Refuses to overwrite existing files unless --force is given."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
FIELDS = ["union", "state", "county", "mode", "local", "confidence", "note", "source", "as_of", "contact"]

SRC = {
    "liuna_il": ("https://midwestlaborers.org/contact-us/find-your-local-map/illinois/", "2025-04"),
    "liuna_ia": ("https://midwestlaborers.org/contact-us/find-your-local-map/iowa/", "2026-10"),
    "cldc": ("https://www.liunachicago.org/about-us", "2026-12"),
    "ubc_map": ("https://www.carpentersunion.org/wp-content/uploads/2025/02/Carpenters-ILoutline.jpg", "2025-02"),
    "ubc_dir": ("https://www.carpentersunion.org/wp-content/uploads/2026/07/MACRC-LOCAL-UNION-OFFICES-AND-MEETING-LOCATION-INFO-2026.pdf", "2026-07"),
    "opc11": ("https://www.opcmialocal11.com/members/resources/wages-and-reporting/", "2026"),
    "opc502": ("https://www.opcmialocal11.com/wp-content/uploads/2026/05/161-362-638-Full-Agmt-2026-2029.pdf", "2026-05"),
    "opc18map": ("https://www.agcil.org/cement-masons-current-agreements.html", "2018"),
    "opc18hwy": ("https://www.agcil.org/uploads/1/3/7/5/137500015/cba_5.1.25_-_4.30.30_local_18_hhu_areas_12_152_152d_206_539.pdf", "2025-05"),
    "opc18bld": ("https://gpcsa.org/wp-content/uploads/CM-Contract-2030.pdf", "2025-05"),
    "opc544": ("https://apps.dot.illinois.gov/eplan/DESENV/042905/64A71-021/PLA%20Agreements/CementMasons.pdf", "2003"),
    "opc143": ("https://www.cibagc.org/docs/wage_addendums/Cement-Masons-Local-143.pdf", "2021"),
    "opc90": ("https://opcmialocal90.org", "2026"),
    "opc538": ("https://opcmia538.org/jurisdiction", "2021-10"),
    "iuoe234": ("https://local.thegazette.com/indianola-ia/iowa-operating-engineers-local-234-641-942-7112", "2026"),
    "iuoe150ia": ("https://www.nlrb.gov/case/25-RD-195949", "2017"),
}

rows = []


def add(union, state, counties, local, conf, src, mode="both", note="", contact=""):
    url, as_of = SRC[src]
    for c in counties:
        rows.append(dict(union=union, state=state, county=c, mode=mode, local=local, confidence=conf,
                         note=note, source=url, as_of=as_of, contact=contact))


def split(s):
    return [x.strip() for x in s.split(",") if x.strip()]


# ---------------- LIUNA ----------------
LIUNA_IL = {
    "Local 727": "Carroll, Jo Daviess, Stephenson, Ogle, Whiteside, Lee",
    "Local 32": "Winnebago, DeKalb",
    "Local 393": "LaSalle, Bureau, Putnam",
    "Local 538": "Henry, Knox, Warren, Henderson",
    "Local 309": "Mercer, Rock Island",
    "Local 996": "Marshall, Woodford, Livingston",
    "Local 751": "Kankakee, Iroquois, Ford",
    "Local 362": "McLean",
    "Local 165": "Peoria",
    "Local 231": "Fulton, McDonough, Hancock, Adams, Schuyler, Brown, Pike, Mason",
    "Local 477": "Cass, Scott, Morgan, Sangamon, Menard, Logan, Christian",
    "Local 703": "De Witt, Piatt, Champaign, Vermilion",
    "Local 159": "Macon, Shelby, Moultrie, Douglas, Edgar, Coles, Clark, Cumberland",
    "Local 1197": "Fayette, Effingham, Jasper, Crawford, Lawrence, Richland, Clay, Marion, Wayne, Wabash, Edwards, Jefferson, White, Hamilton",
    "Local 773": "Perry, Jackson, Franklin, Williamson, Saline, Gallatin, Union, Johnson, Pope, Hardin, Pulaski, Massac, Alexander",
    "Local 218": "Greene, Jersey, Calhoun",
    "Local 338": "Macoupin",
    "Local 1084": "Montgomery",
    "Local 459": "Monroe, Randolph, Washington",
}
for local, cs in LIUNA_IL.items():
    add("LIUNA", "IL", split(cs), local, "Confirmed", "liuna_il")
# Stark: east half 996 is a polygon (split_specs); west half 538 here
add("LIUNA", "IL", ["Stark"], "Local 538", "Likely", "liuna_il", note="West half of Stark. East half is Local 996 (per Local 996).")
# Tazewell: East Peoria area 165 is a polygon; rest 231
add("LIUNA", "IL", ["Tazewell"], "Local 231", "Likely", "liuna_il",
    note="Map lists 165 and 231. Old East Peoria city limits are Local 165 (NLRB 25-RC-113976); rest inferred 231.")
SWIL = "Southwestern Illinois Laborers' District Council"
multi = {"Madison": ["Local 44", "Local 218", "Local 338", "Local 397", "Local 670"],
         "St. Clair": ["Local 100", "Local 459", "Local 670", "Local 742"],
         "Clinton": ["Local 581", "Local 670", "Local 742"],
         "Bond": ["Local 622", "Local 1084"]}
for county, locals_ in multi.items():
    for lc in locals_:
        note = "County is split among these locals; exact lines are not published. Call the district council."
        if lc == "Local 670":
            note += " Local 670 may be defunct."
        add("LIUNA", "IL", [county], lc, "Confirmed", "liuna_il", note=note, contact=SWIL)
add("LIUNA", "IL", split("Cook, DuPage, Lake, Will, Kane, Kendall, McHenry, Grundy, Boone"), "Unknown", "Unknown", "cldc",
    note="Chicago Laborers' District Council — local unknown.", contact="Chicago Laborers' District Council")
LIUNA_IA = {
    "Local 309": "Clinton, Scott, Muscatine",
    "Local 43": "Howard, Chickasaw, Winneshiek, Allamakee, Fayette, Clayton, Bremer, Black Hawk, Buchanan, Delaware, Dubuque, Benton, Linn, Jones, Jackson, Iowa, Johnson, Cedar, Washington",
    "Local 538": "Audubon, Guthrie, Cass, Adair, Union, Ringgold, Clarke, Decatur, Lucas, Wayne, Monroe, Appanoose, Mahaska, Wapello, Davis, Keokuk, Jefferson, Van Buren, Henry, Louisa, Des Moines, Lee",
    "Local 1140": "Harrison, Shelby, Pottawattamie, Mills, Montgomery, Adams, Fremont, Page, Taylor",
    "Local 177": "Lyon, Osceola, Dickinson, Clay, O'Brien, Sioux, Plymouth, Cherokee, Buena Vista, Woodbury, Ida, Sac, Monona, Crawford, Emmet, Palo Alto, Pocahontas, Calhoun, Carroll, Greene, Webster, Humboldt, Kossuth, Winnebago, Hancock, Wright, Hamilton, Boone, Story, Marshall, Tama, Hardin, Grundy, Butler, Franklin, Cerro Gordo, Worth, Mitchell, Floyd, Poweshiek, Jasper, Polk, Dallas, Madison, Warren, Marion",
}
for local, cs in LIUNA_IA.items():
    add("LIUNA", "IA", split(cs), local, "Confirmed", "liuna_ia")

# ---------------- UBC (Carpenters) ----------------
UBC_IL = {
    "Local 4": "Rock Island, Henry, Mercer, Henderson",
    "Local 174": "Will, Kendall, Grundy, Kankakee, Iroquois, LaSalle, Bureau, Putnam, Marshall, Stark",
    "Local 237": "Peoria, Tazewell, Woodford, Knox, Fulton, Mason, McLean, Livingston, Ford, De Witt",
    "Local 243": "Champaign, Vermilion, Douglas, Moultrie, Coles, Edgar, Shelby, Cumberland, Clark, Effingham, Jasper, Crawford",
    "Local 250": "McHenry, Lake",
    "Local 270": "Sangamon, Macon, Logan, Menard, Cass, Morgan, Scott, Christian, Montgomery, Macoupin, Greene, Pike, Adams, Brown, Schuyler, Hancock, McDonough, Warren, Piatt",
    "Local 662": "St. Clair, Monroe, Clinton, Washington, Randolph, Perry, Jefferson, Wayne, Franklin, Hamilton, White, Jackson, Williamson, Saline, Gallatin, Union, Johnson, Pope, Hardin, Alexander, Pulaski, Massac",
    "Local 664": "Madison, Jersey, Calhoun, Bond, Fayette, Marion, Clay, Richland, Lawrence, Edwards, Wabash",
    "Local 790": "Jo Daviess, Stephenson, Carroll, Whiteside, Lee, DeKalb",
    "Local 792": "Winnebago, Boone, Ogle",
    "Local 1889": "Kane, DuPage",
}
for local, cs in UBC_IL.items():
    add("UBC", "IL", split(cs), local, "Confirmed", "ubc_map")
MACRC = "Mid-America Carpenters Regional Council"
add("UBC", "IL", ["Cook"], "Unknown", "Unknown", "ubc_map",
    note="Cook County general locals are 1, 10, 13, 58 and 272; split not published.", contact=MACRC)
add("UBC", "IA", split("Scott, Muscatine, Louisa"), "Local 4", "Confirmed", "ubc_map")
add("UBC", "IA", split("Linn, Benton, Jones, Tama"), "Local 308", "Likely", "ubc_dir", note="Inferred from a 2013 strike report; not a published jurisdiction list.")
add("UBC", "IA", ["Johnson"], "Local 1260", "Likely", "ubc_dir", note="Inferred from federal wage determination; not a published jurisdiction list.")
add("UBC", "IA", ["Dubuque"], "Local 678", "Likely", "ubc_dir", note="Inferred from federal wage determination; not a published jurisdiction list.")
add("UBC", "IA", ["Polk"], "Local 106", "Likely", "ubc_dir", note="Inferred (Des Moines metro); not a published jurisdiction list.")
add("UBC", "IA", ["Woodbury"], "Local 948", "Likely", "ubc_dir", note="Inferred from office location only.")

# ---------------- OPCMIA (Cement Masons) ----------------
OPC_IL = [
    ("Cook, DuPage", "Local 502", "Confirmed", "opc502", "both", ""),
    ("Lake", "Local 11 / Area 362", "Confirmed", "opc11", "both", ""),
    ("Will, Grundy", "Local 11 / Area 161", "Confirmed", "opc11", "both", ""),
    ("Kane, McHenry, Kendall, DeKalb", "Local 11 / Area 638", "Confirmed", "opc11", "both", ""),
    ("Kankakee, Iroquois", "Local 11 / Area 037", "Confirmed", "opc11", "both", ""),
    ("LaSalle, Bureau", "Local 11 / Area 297", "Confirmed", "opc11", "both", ""),
    ("Putnam", "Local 11 / Area 858", "Confirmed", "opc11", "both", ""),
    ("Winnebago, Boone", "Local 11 / Area 382", "Confirmed", "opc11", "both", ""),
    ("Jo Daviess, Stephenson, Carroll, Ogle, Whiteside, Lee", "Local 11 / Area 587", "Confirmed", "opc11", "both", ""),
    ("Rock Island", "Local 18 / Area 544", "Likely", "opc544", "both", "Area 544 county text is from a 2003 agreement."),
    ("Mercer", "Local 18 / Area 544", "Likely", "opc544", "both", "Part south of Rt 17 and east of Rt 94 is Area 12 (building) / 206 (highway)."),
    ("Henderson", "Local 18 / Area 539", "Likely", "opc18map", "both", "North of US 34 is Area 544."),
    ("Knox, Warren", "Local 18 / Area 12", "Confirmed", "opc18bld", "building", ""),
    ("Knox, Warren", "Local 18 / Area 206", "Confirmed", "opc18hwy", "highway", ""),
    ("Peoria, Tazewell, Mason", "Local 18 / Area 12", "Confirmed", "opc18bld", "both", ""),
    ("Fulton", "Local 18 / Area 12", "Confirmed", "opc18bld", "building", ""),
    ("Fulton", "Local 18 / Area 12", "Likely", "opc18hwy", "highway", "Highway: Area 12 south of Rt 8 and east of Rt 78; Area 206 north of Rt 9 and west of Rt 78. Between the routes, confirm."),
    ("Fulton", "Local 18 / Area 206", "Likely", "opc18hwy", "highway", "Highway: Area 12 south of Rt 8 and east of Rt 78; Area 206 north of Rt 9 and west of Rt 78. Between the routes, confirm."),
    ("Logan", "Local 18 / Area 12", "Confirmed", "opc18bld", "building", ""),
    ("Logan", "Local 18 / Area 539", "Confirmed", "opc18hwy", "highway", ""),
    ("Marshall", "Local 18 / Area 12", "Likely", "opc18map", "both", "East part of the county is unlabeled on the source map."),
    ("Woodford", "Local 18 / Area 152", "Confirmed", "opc18map", "both", "North and west of Rt 116 is Area 12."),
    ("McLean, De Witt, Macon", "Local 18 / Area 152", "Confirmed", "opc18map", "both", ""),
    ("Livingston", "Local 18 / Area 152", "Likely", "opc18map", "both", "Northwest corner (Streator area) uncertain."),
    ("Hancock, McDonough, Adams, Brown, Schuyler, Pike, Scott, Cass, Morgan, Menard, Sangamon, Christian", "Local 18 / Area 539", "Confirmed", "opc18map", "both", ""),
    ("Champaign, Vermilion, Ford, Piatt, Douglas, Edgar, Coles, Moultrie, Cumberland, Clark", "Local 143 / District 5", "Confirmed", "opc143", "both", ""),
    ("Shelby", "Local 143 / District 5", "Confirmed", "opc143", "both", "Local 18 highway agreement also claims part of Shelby County."),
    ("Effingham, Fayette, Jasper, Crawford, Clay, Richland, Lawrence, Marion, Wayne, Edwards, Wabash, Jefferson, Hamilton, White", "Local 143 / District 7", "Likely", "opc18map", "both", ""),
    ("Washington", "Local 143 / District 8", "Confirmed", "opc18map", "both", ""),
    ("Madison, St. Clair, Monroe, Clinton, Bond, Calhoun, Greene, Jersey, Macoupin", "Local 90", "Confirmed", "opc90", "both", ""),
    ("Montgomery", "Local 90", "Confirmed", "opc90", "both", "Northeast part (Nokomis, Ohlman, Wenonah) is Local 18 / Area 539 for highway work."),
    ("Randolph, Perry, Franklin, Jackson, Williamson, Saline, Gallatin, Union, Johnson, Pope, Hardin, Alexander, Pulaski, Massac", "Local 143", "Likely", "opc143", "both", "Unconfirmed; Local 143 covers Champaign and southern Illinois."),
]
for cs, local, conf, src, mode, note in OPC_IL:
    add("OPCMIA", "IL", split(cs), local, conf, src, mode=mode, note=note)
add("OPCMIA", "IL", split("Henry, Stark"), "Unknown", "Unknown", "opc18map", note="No source names a local; likely Local 18.", contact="Local 18 / Area 544")
add("OPCMIA", "IA", ["Scott"], "Local 18 / Area 544", "Likely", "opc544")
OVERLAP = "Both Local 11 (Area 587) and Local 538 claim this county. Confirm with both."
for c in split("Dubuque, Delaware, Allamakee, Clayton, Jackson"):
    add("OPCMIA", "IA", [c], "Local 11 / Area 587", "Confirmed", "opc11", note=OVERLAP)
    add("OPCMIA", "IA", [c], "Local 538", "Likely", "opc538", note=OVERLAP)
add("OPCMIA", "IA", ["Jones"], "Local 538", "Likely", "opc538", note="East half is Local 11 / Area 587.")

# ---------------- IUOE ----------------
add("IUOE", "IA", split("Cedar, Clinton, Muscatine, Louisa, Des Moines, Lee"), "Local 150 – District 8", "Likely", "iuoe150ia",
    mode="highway", note="Highway coverage unverified — may be Local 234.")


def fill_rest(union, state, local, conf, src, note="", contact="", exclude=()):
    have = {r["county"] for r in rows if r["union"] == union and r["state"] == state and r["mode"] == "both"}
    fc = json.loads((DATA / "counties.geojson").read_text(encoding="utf-8"))
    rest = sorted(f["properties"]["county"] for f in fc["features"] if f["properties"]["state"] == state)
    add(union, state, [c for c in rest if c not in have and c not in exclude], local, conf, src, note=note, contact=contact)


IUOE150_IA = split("Cedar, Clinton, Muscatine, Louisa, Des Moines, Lee, Scott")
fill_rest("UBC", "IA", "Unknown", "Unknown", "ubc_dir", note="Iowa joined MACRC in Jan 2026; county list not yet published.", contact=MACRC)
fill_rest("OPCMIA", "IA", "Local 538", "Likely", "opc538", note="From Local 538's 2021 jurisdiction map; Local 21 (Des Moines) appears merged into 538.")
fill_rest("IUOE", "IA", "Local 234", "Likely", "iuoe234", note="Local 234 reports jurisdiction over 92 Iowa counties; no official county list found.", exclude=IUOE150_IA)


LOCALS = [
    # union, local, name_city, address, phone, website
    ("CONTACT", "Mid-America Carpenters Regional Council", "Chicago, IL", "12 E. Erie St., Chicago, IL", "312-787-3076", "https://www.carpentersunion.org"),
    ("CONTACT", "Chicago Laborers' District Council", "Chicago area", "", "", "https://www.liunachicago.org"),
    ("CONTACT", SWIL, "Metro East", "", "", ""),
    ("CONTACT", "Great Plains Laborers' District Council", "Peoria, IL", "4208 W. Partridge Way, Unit 2, Peoria, IL 61615", "(309) 692-8750", "https://www.greatplainslaborer.org"),
    ("CONTACT", "Downstate Illinois Laborers' District Council", "Collinsville, IL", "19 Gateway Drive, Collinsville, IL 62234", "(618) 234-2704", "https://dilldc.org/"),
    ("CONTACT", "Local 18 / Area 544", "Rock Island, IL", "101 31st Ave W, Rock Island, IL", "(309) 737-0383", "https://www.opcmia18.com"),
    ("UBC", "Local 106", "Altoona, IA", "", "515-262-8079", ""),
    ("UBC", "Local 308", "Cedar Rapids, IA", "", "319-363-0279", ""),
    ("UBC", "Local 678", "Dubuque, IA", "", "563-582-8521", ""),
    ("UBC", "Local 948", "Sioux City, IA", "", "712-255-1567", ""),
    ("UBC", "Local 1260", "Iowa City, IA", "", "319-338-1638", ""),
    ("OPCMIA", "Local 18 / Area 544", "Rock Island, IL", "101 31st Ave W, Rock Island, IL", "(309) 737-0383", "https://www.opcmia18.com"),
    ("OPCMIA", "Local 538", "Omaha, NE (Des Moines office)", "1224 E. Diehl Ave, Des Moines, IA", "", "https://opcmia538.org"),
    ("OPCMIA", "Local 502", "Bellwood, IL", "", "", ""),
    ("OPCMIA", "Local 90", "Troy, IL", "", "", "https://opcmialocal90.org"),
    ("IUOE", "Local 234", "Des Moines, IA", "4880 Hubbell Ave, Des Moines, IA", "", ""),
    ("IUOE", "Local 649", "Peoria, IL", "6408 W. Plank Rd., Peoria, IL 61604", "309-697-0070", "https://iuoe649.org"),
    ("IUOE", "Local 965", "Springfield, IL", "3520 E. Cook St., Springfield, IL 62703", "217-528-9659", "https://www.iuoe965.org"),
    ("IUOE", "Local 841", "Terre Haute, IN (IL office: Oakwood, IL)", "616 S. Oakwood St., Oakwood, IL 61858", "217-354-4858", "https://iuoelocal841.com"),
    ("IUOE", "Local 520", "Granite City, IL", "520 Engineer Rd., Granite City, IL 62040", "", "https://oe520.org"),
    ("IUOE", "Local 318", "Marion, IL", "3310 Water Tower Rd., Marion, IL 62959", "", ""),
    ("IUOE", "Local 150 – District 8", "Local 150 (Quad Cities district)", "", "", "https://www.asiplocal150.org"),
]
for i in range(1, 9):
    LOCALS.append(("IUOE", f"Local 150 – District {i}", "Local 150", "", "", "https://www.asiplocal150.org"))
UBC_CITY = {"Local 4": "East Moline, IL", "Local 174": "Joliet, IL", "Local 237": "East Peoria, IL", "Local 243": "Champaign, IL",
            "Local 250": "Lakemoor, IL", "Local 270": "Springfield, IL", "Local 662": "Freeburg, IL", "Local 664": "Wood River, IL",
            "Local 790": "Rock Falls, IL", "Local 792": "Rockford, IL", "Local 1889": "Lisle, IL"}
for k, v in UBC_CITY.items():
    LOCALS.append(("UBC", k, v, "", "", ""))
LIUNA_CITY = {"Local 309": "Rock Island, IL", "Local 43": "Cedar Rapids, IA", "Local 538": "East Galesburg, IL",
              "Local 1140": "Omaha, NE", "Local 177": "Des Moines, IA", "Local 622": "Greenville, IL"}


def build_locals():
    seen = {(u, l) for u, l, *_ in LOCALS}
    out = list(LOCALS)
    for r in rows:
        key = (r["union"], r["local"])
        if r["local"] != "Unknown" and key not in seen:
            seen.add(key)
            city = LIUNA_CITY.get(r["local"], "") if r["union"] == "LIUNA" else ""
            out.append((r["union"], r["local"], city, "", "", ""))
    return out


def write(force=False):
    a, l = DATA / "assignments.csv", DATA / "locals.csv"
    if (a.exists() or l.exists()) and not force:
        sys.exit("assignments.csv / locals.csv already exist; they are hand-edited now. Use --force to overwrite.")
    extra = ROOT / "docs" / "research" / "iuoe-illinois.json"
    if extra.exists():
        for r in json.loads(extra.read_text(encoding="utf-8")):
            rows.append({k: r.get(k, "") for k in FIELDS})
    with a.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    with l.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["union", "local", "name_city", "address", "phone", "website"])
        w.writerows(build_locals())


if __name__ == "__main__":
    write(force="--force" in sys.argv)
