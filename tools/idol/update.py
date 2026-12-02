"""Daily IDOL prevailing-wage updater.

Fetches the county PDF list, downloads every PDF, and re-parses only when something changed.
It validates before publishing to site/data/il_rates.json. Issues are returned (and written to
build/issues.md by main()) for the GitHub workflow to open as an Issue."""
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from tools.idol.parse import GROUPS, parse_county, trade_group

ROOT = Path(__file__).resolve().parents[2]
SITE = "https://labor.illinois.gov"
INDEX_URL = SITE + "/laws-rules/conmed/current-prevailing-rates.html"
LIST_URL = SITE + "/content/soi/idol/en/laws-rules/conmed/current-prevailing-rates/jcr:content/responsivegrid/container/container_293684588/container/list.model.json"
PARSER_VERSION = 2  # bump whenever parse.py output changes, to force a re-parse
NAME_MAP = {"Dewitt": "De Witt", "DeWitt": "De Witt", "St Clair": "St. Clair", "Jo Daviess": "Jo Daviess"}


def requests_fetch(url: str) -> bytes:
    import requests
    r = requests.get(url, timeout=120, headers={"User-Agent": "union-map-rate-checker"})
    r.raise_for_status()
    return r.content


def run_pdftotext(data: bytes) -> str:
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "in.pdf"
        pdf.write_bytes(data)
        out = subprocess.run(["pdftotext", "-raw", str(pdf), "-"], capture_output=True, check=True)
        return out.stdout.decode("utf-8", errors="replace")


def parse_list(model: dict) -> dict:
    pdfs, folders = {}, Counter()
    for it in model.get("filterItems", []):
        url = it.get("url", "")
        if not url.lower().endswith(".pdf"):
            continue
        name = NAME_MAP.get(it["title"].strip(), it["title"].strip())
        pdfs[name] = SITE + url if url.startswith("/") else url
        folders[url.rstrip("/").split("/")[-2]] += 1
    return {"folder": folders.most_common(1)[0][0] if folders else None, "pdfs": pdfs}


def _load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=0, separators=(",", ":")), encoding="utf-8")


def _il_counties(data_dir: Path) -> list[str]:
    fc = _load(data_dir / "counties.geojson", {"features": []})
    return sorted(f["properties"]["county"] for f in fc["features"] if f["properties"]["state"] == "IL")


def run(data_dir: Path, fetch=requests_fetch, pdftotext=run_pdftotext, archive_dir: Path | None = None, force: bool = False) -> dict:
    data_dir = Path(data_dir)
    archive_dir = Path(archive_dir) if archive_dir else data_dir.parent / "archive"
    issues = []
    status = _load(data_dir / "rates_status.json", {})
    old = _load(data_dir / "il_rates.json", None)
    idx = parse_list(json.loads(fetch(LIST_URL)))
    status["last_checked"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status["latest_index_folder"] = idx["folder"]

    expected = _il_counties(data_dir)
    missing = [c for c in expected if c not in idx["pdfs"]]
    unknown = [c for c in idx["pdfs"] if c not in expected]
    if missing:
        issues.append(f"IDOL list is missing counties: {', '.join(missing)}")
    if unknown:
        issues.append(f"IDOL list has unrecognized county names: {', '.join(unknown)}")

    pdf_bytes, hashes = {}, {}
    for county, url in idx["pdfs"].items():
        try:
            pdf_bytes[county] = fetch(url)
            hashes[county] = hashlib.sha256(pdf_bytes[county]).hexdigest()
        except Exception as e:  # noqa: BLE001
            issues.append(f"{county}: download failed ({e})")

    changed = force or not old or old.get("parser_version") != PARSER_VERSION or old.get("folder") != idx["folder"] or any(
        old["counties"].get(c, {}).get("hash") != h for c, h in hashes.items())
    if not changed and not issues:
        _dump(data_dir / "rates_status.json", status)
        return {"changed": False, "published": False, "issues": []}

    counties, posted = {}, Counter()
    for county, data in pdf_bytes.items():
        try:
            parsed = parse_county(pdftotext(data))
        except Exception as e:  # noqa: BLE001
            issues.append(f"{county}: could not read PDF ({e})")
            continue
        groups = {trade_group(r["trade"]) for r in parsed["rows"]}
        lacking = [g for g in GROUPS if g not in groups]
        if not parsed["rows"] or lacking:
            issues.append(f"{county}: parsed rates are incomplete (missing {', '.join(lacking) or 'all rows'})")
            continue
        if any(r["base"] <= 0 for r in parsed["rows"]):
            issues.append(f"{county}: a base rate is zero or negative")
            continue
        if parsed["posted"]:
            posted[parsed["posted"]] += 1
        counties[county] = {"pdf": idx["pdfs"][county], "hash": hashes[county], **parsed}

    blocking = [i for i in issues]
    if blocking or len(counties) != len(expected):
        status.setdefault("published_folder", old.get("folder") if old else None)
        _dump(data_dir / "rates_status.json", status)
        return {"changed": True, "published": False, "issues": issues}

    regions_changed = []
    if old:
        for c, v in counties.items():
            if old["counties"].get(c, {}).get("regions") != v["regions"]:
                regions_changed.append(c)
            old_file = _load(data_dir / "rates" / f"{c}.json", {"rows": []})
            old_trades = {r["trade"] for r in old_file["rows"]}
            gone = old_trades - {r["trade"] for r in v["rows"]}
            if gone:
                issues.append(f"{c}: trades no longer listed: {', '.join(sorted(gone))}")
    if regions_changed:
        issues.append("Region definitions changed — review wage region polygons for: " + ", ".join(sorted(regions_changed)))

    post = posted.most_common(1)[0][0] if posted else None
    for c, v in counties.items():
        _dump(data_dir / "rates" / f"{c}.json", {"county": c, **{k: v[k] for k in ("posted", "pdf", "rows", "regions", "class_text")}})
    rates = {"posted": post, "folder": idx["folder"], "parser_version": PARSER_VERSION, "index_url": INDEX_URL,
             "regions_changed": sorted(regions_changed),
             "counties": {c: {k: v[k] for k in ("pdf", "hash", "regions")} for c, v in counties.items()}}
    _dump(data_dir / "il_rates.json", rates)
    _dump(archive_dir / f"{post or idx['folder']}.json", {**rates, "counties": counties})
    status["published_folder"] = idx["folder"]
    _dump(data_dir / "rates_status.json", status)
    _fill_region_text(data_dir, counties)
    return {"changed": True, "published": True, "issues": issues}


def _fill_region_text(data_dir: Path, counties: dict) -> None:
    path = data_dir / "wage_regions.geojson"
    if not path.exists():
        return
    fc = _load(path, None)
    for f in fc["features"]:
        p = f["properties"]
        defs = counties.get(p["county"], {}).get("regions", {})
        key = p.get("definition_key")
        if key and key in defs:
            p["definition_text"] = defs[key]
    path.write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")


def write_issue(result: dict, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    head = "Published new IL prevailing wage rates." if result["published"] else "IL prevailing wage update was NOT published; the site keeps the previous rates."
    path.write_text(head + "\n\n" + "\n".join(f"- {i}" for i in result["issues"]) + "\n", encoding="utf-8")
    return path


def main(data_dir=ROOT / "site" / "data", archive_dir=ROOT / "archive" / "idol",
         issue_path=ROOT / "build" / "issues.md", fetch=requests_fetch, pdftotext=run_pdftotext, force=False):
    try:
        res = run(data_dir, fetch=fetch, pdftotext=pdftotext, archive_dir=archive_dir, force=force)
    except Exception as e:  # noqa: BLE001 — e.g. IDOL renamed/removed the PDF list feed
        res = {"changed": False, "published": False,
               "issues": [f"The rate check failed before reading any PDFs: {type(e).__name__}: {e}. "
                          f"IDOL may have moved its county list ({LIST_URL})."]}
    print(json.dumps(res, indent=1))
    if res["issues"]:
        write_issue(res, issue_path)
    return 0


if __name__ == "__main__":
    sys.exit(main(force="--force" in sys.argv))
