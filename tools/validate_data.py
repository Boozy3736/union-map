"""Check assignments.csv / locals.csv against the county list. Exit 1 on errors."""
import csv
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
MODES = ("building", "highway", "both")
CONFIDENCE = ("Confirmed", "Likely", "Unknown")
FULL_COVER = 0.98


def read_csv(path: Path) -> list[dict]:
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    rows = list(csv.DictReader(io.StringIO(text)))
    return [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in rows if any((v or "").strip() for v in r.values())]


def _local150_full(counties_fc) -> set:
    from tools.kml150 import kml_to_features
    u = unary_union([shape(f["geometry"]) for f in kml_to_features(sorted((ROOT / "sources" / "local150").glob("D*.kml")))]).buffer(0)
    out = set()
    for f in counties_fc["features"]:
        g = shape(f["geometry"])
        if g.intersection(u).area / g.area > FULL_COVER:
            out.add((f["properties"]["state"], f["properties"]["county"]))
    return out


def _overridden_rows(assignments: Path, counties_fc, special_path: Path) -> list[str]:
    """Rows a drawn area completely covers never show on the page (drawn areas win), so editing them has no effect."""
    if not special_path.exists():
        return []
    special = [(f["properties"], shape(f["geometry"]).buffer(0)) for f in json.loads(special_path.read_text(encoding="utf-8"))["features"]]
    shapes = {(f["properties"]["state"], f["properties"]["county"]): shape(f["geometry"]).buffer(0) for f in counties_fc["features"]}
    cache, out = {}, []
    for i, r in enumerate(read_csv(assignments), start=2):
        key = (r.get("union"), r.get("mode"), r.get("state"), r.get("county"))
        if (key[2], key[3]) not in shapes:
            continue
        if key not in cache:
            modes = {"both"} | ({r.get("mode")} if r.get("mode") != "both" else {"building", "highway"})
            g = shapes[(key[2], key[3])]
            areas = [a for p, a in special if p["union"] == r.get("union") and p["mode"] in modes and a.intersects(g)]
            cache[key] = bool(areas) and g.intersection(unary_union(areas)).area / g.area > FULL_COVER
        if cache[key]:
            out.append(f"assignments.csv line {i}: {key[2]}/{key[3]} {key[0]} {key[1]} row has no effect - a drawn area "
                       f"(Local 150 districts or tools/split_specs.json) covers this whole county, so edit that instead")
    return out


def validate(assignments: Path, locals_: Path, counties: Path, unions: Path | None = None) -> list[str]:
    from tools.unions import load_unions
    union_list = load_unions(unions or Path(counties).parent / "unions.json")
    UNIONS = [u["key"] for u in union_list]
    FULL = {u["key"] for u in union_list if u.get("all_counties")}
    errors = []
    fc = json.loads(Path(counties).read_text(encoding="utf-8"))
    names = {(f["properties"]["state"], f["properties"]["county"]) for f in fc["features"]}
    local_rows = read_csv(locals_)
    known_locals = {(r["union"], r["local"]) for r in local_rows}
    contacts = {r["local"] for r in local_rows if r["union"] == "CONTACT"} | {r["local"] for r in local_rows}

    modes = defaultdict(set)
    for i, r in enumerate(read_csv(assignments), start=2):
        where = f"assignments.csv line {i}"
        key = (r.get("state", ""), r.get("county", ""))
        if r.get("union") not in UNIONS:
            errors.append(f"{where}: unknown union {r.get('union')!r}")
            continue
        if key not in names:
            errors.append(f"{where}: unknown county {key[0]}/{key[1]}")
            continue
        if r.get("mode") not in MODES:
            errors.append(f"{where}: bad mode {r.get('mode')!r}")
        if r.get("confidence") not in CONFIDENCE:
            errors.append(f"{where}: bad confidence {r.get('confidence')!r}")
        if r.get("confidence") == "Unknown":
            if not r.get("contact"):
                errors.append(f"{where}: Unknown row needs a contact")
            elif r["contact"] not in contacts:
                errors.append(f"{where}: contact {r['contact']!r} not in locals.csv")
        elif (r["union"], r.get("local", "")) not in known_locals:
            errors.append(f"{where}: {r['union']} {r.get('local')!r} not in locals.csv")
        modes[(r["union"],) + key].add(r.get("mode"))

    errors += _overridden_rows(assignments, fc, Path(counties).parent / "special_areas.geojson")
    full150 = _local150_full(fc)
    for union in UNIONS:
        if union not in FULL:
            continue  # partial-coverage union: counties without rows show as 'no information yet'
        for st, county in sorted(names):
            if union == "IUOE" and (st, county) in full150:
                continue
            m = modes.get((union, st, county), set())
            if not ("both" in m or {"building", "highway"} <= m):
                errors.append(f"missing {st}/{county} {union} (modes present: {sorted(m) or 'none'})")
    return errors


if __name__ == "__main__":
    d = ROOT / "site" / "data"
    errs = validate(d / "assignments.csv", d / "locals.csv", d / "counties.geojson")
    print("\n".join(errs) or "OK")
    sys.exit(1 if errs else 0)
