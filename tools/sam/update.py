"""Daily Davis-Bacon updater: active Illinois/Iowa wage determinations from SAM.gov.

Writes site/data/db/index.json (which determinations apply to each county and type) and one
site/data/db/<WD>.json per determination (parsed rows). Residential-only determinations are skipped.
Nothing is written unless every county has at least one Building and one Heavy/Highway determination
and every changed document parsed."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from tools.sam.parse import fix_county, parse_wd

ROOT = Path(__file__).resolve().parents[2]
SEARCH = "https://sam.gov/api/prod/sgs/v1/search/"
DOC = "https://sam.gov/api/prod/wdol/v1/wd/{num}/{rev}"
PUBLIC = "https://sam.gov/wage-determination/{num}/{rev}"
STATES = {"IL": "Illinois", "IA": "Iowa"}
TYPES = ("Building", "Heavy", "Highway")
UA = {"User-Agent": "union-map-rate-checker"}
PARSER_VERSION = 3  # bump when tools/sam/parse.py output changes, to re-read every determination


def sam_search(state_name: str) -> list[dict]:
    import requests
    out, page = [], 0
    while True:
        r = requests.get(SEARCH, params={"index": "dbra", "page": page, "size": 100, "mode": "search",
                                          "is_active": "true", "q": state_name}, headers=UA, timeout=60)
        r.raise_for_status()
        j = r.json()
        res = j.get("_embedded", {}).get("results", [])
        out += res
        if not res or len(out) >= j["page"]["totalElements"]:
            return out
        page += 1


def sam_doc(num: str, rev: int) -> str:
    import requests
    r = requests.get(DOC.format(num=num, rev=rev), headers=UA, timeout=60)
    r.raise_for_status()
    t = r.json()["document"]
    return t[1:-1] if t.startswith('"') and t.endswith('"') else t


def _dump(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8", newline="\n")


def run(data_dir: Path, search=sam_search, fetch_doc=sam_doc) -> dict:
    data_dir = Path(data_dir)
    out_dir = data_dir / "db"
    old = json.loads((out_dir / "index.json").read_text(encoding="utf-8")) if (out_dir / "index.json").exists() else {"wds": {}}
    fc = json.loads((data_dir / "counties.geojson").read_text(encoding="utf-8"))
    names = {st: {f["properties"]["county"] for f in fc["features"] if f["properties"]["state"] == st} for st in STATES}
    issues, wds, counties = [], {}, {}

    for st, name in STATES.items():
        for x in search(name):
            num = x.get("fullReferenceNumber", "")
            if not (x.get("isActive") and x.get("type", {}).get("code") == "DBA" and num.startswith(st)):
                continue
            types = [t for t in x.get("constructionTypes", []) if t in TYPES]
            if not types:
                continue  # residential-only
            cs = [fix_county(c["value"]) for c in x.get("location", {}).get("state", {}).get("counties", [])]
            unknown = [c for c in cs if c not in names[st]]
            if unknown:
                issues.append(f"{num}: unrecognized county names {unknown}")
            wds[num] = {"rev": x.get("revisionNumber", 0), "types": types, "modified": (x.get("modifiedDate") or "")[:10],
                        "counties": [c for c in cs if c in names[st]], "state": st}
            for c in wds[num]["counties"]:
                for t in types:
                    counties.setdefault(f"{st}|{c}", {}).setdefault(t, []).append(num)

    for st in STATES:
        for c in sorted(names[st]):
            have = counties.get(f"{st}|{c}", {})
            if "Building" not in have:
                issues.append(f"{st} {c}: no active Building determination found")
            if "Heavy" not in have and "Highway" not in have:
                issues.append(f"{st} {c}: no active Heavy/Highway determination found")

    changed, parsed = [], {}
    for num, w in wds.items():
        same_parser = old.get("parser_version") == PARSER_VERSION
        if same_parser and old["wds"].get(num, {}).get("rev") == w["rev"] and (out_dir / f"{num}.json").exists():
            continue
        changed.append(num)
        try:
            d = parse_wd(fetch_doc(num, w["rev"]))
        except Exception as e:  # noqa: BLE001
            issues.append(f"{num}: could not download or read ({e})")
            continue
        if d.get("number") != num or len(d["rows"]) < 3:
            issues.append(f"{num}: document did not parse (number {d.get('number')}, {len(d['rows'])} rows)")
            continue
        parsed[num] = {**d, "rev": w["rev"], "url": PUBLIC.format(num=num, rev=w["rev"])}

    removed = [n for n in old["wds"] if n not in wds]
    if not changed and not removed and not issues:
        return {"changed": False, "published": False, "issues": []}
    if issues:
        return {"changed": True, "published": False, "issues": issues}

    for num, d in parsed.items():
        _dump(out_dir / f"{num}.json", d)
        wds[num]["scope"] = d["scope"]
        wds[num]["published"] = d["published"]
    for num, w in wds.items():
        if num not in parsed:
            w["scope"] = old["wds"].get(num, {}).get("scope", "")
            w["published"] = old["wds"].get(num, {}).get("published", "")
    for n in removed:
        (out_dir / f"{n}.json").unlink(missing_ok=True)
    _dump(out_dir / "index.json", {"checked": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parser_version": PARSER_VERSION,
                                   "wds": wds, "counties": counties})
    return {"changed": True, "published": True, "issues": [], "updated": sorted(parsed), "removed": removed}


def main():
    try:
        res = run(ROOT / "site" / "data")
    except Exception as e:  # noqa: BLE001 — e.g. SAM.gov search down or changed
        res = {"changed": False, "published": False, "issues": [f"Davis-Bacon check failed: {type(e).__name__}: {e}"]}
    print(json.dumps({k: (v if k != "issues" else v[:20]) for k, v in res.items()}, indent=1))
    if res["issues"]:
        p = ROOT / "build" / "issues.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        head = "Davis-Bacon update was NOT published; the site keeps the previous determinations."
        with p.open("a", encoding="utf-8") as fh:
            fh.write(f"\n{head}\n\n" + "\n".join(f"- {i}" for i in res["issues"][:50]) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
