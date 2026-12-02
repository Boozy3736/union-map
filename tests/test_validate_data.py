import csv
import io
import shutil

from helpers import DATA
from tools.validate_data import validate

A, L, C = DATA / "assignments.csv", DATA / "locals.csv", DATA / "counties.geojson"


def _rewrite(tmp_path, keep):
    text = A.read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    out = tmp_path / "assignments.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys())
        w.writeheader()
        for r in rows:
            r = keep(r)
            if r:
                w.writerow(r)
    return out


def test_every_county_has_every_union_and_mode():
    assert validate(A, L, C) == []


def test_validator_catches_missing_county(tmp_path):
    trimmed = _rewrite(tmp_path, lambda r: None if (r["union"], r["state"], r["county"]) == ("LIUNA", "IA", "Scott") else r)
    assert any("IA/Scott LIUNA" in e for e in validate(trimmed, L, C))


def test_validator_catches_unknown_county_name(tmp_path):
    bad = _rewrite(tmp_path, lambda r: {**r, "county": "Rock Islnd"} if r["county"] == "Rock Island" else r)
    assert any("Rock Islnd" in e for e in validate(bad, L, C))


def test_validator_catches_unknown_local(tmp_path):
    bad = _rewrite(tmp_path, lambda r: {**r, "local": "Local 99999"} if (r["union"], r["county"]) == ("LIUNA", "Knox") else r)
    assert any("Local 99999" in e for e in validate(bad, L, C))


def test_unknown_rows_need_a_contact(tmp_path):
    bad = _rewrite(tmp_path, lambda r: {**r, "contact": ""} if r["confidence"] == "Unknown" else r)
    assert any("contact" in e for e in validate(bad, L, C))


def test_excel_bom_and_crlf_accepted(tmp_path):
    out = tmp_path / "assignments.csv"
    out.write_bytes(b"\xef\xbb\xbf" + A.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert validate(out, L, C) == []


def test_rows_overridden_by_drawn_area_are_flagged(tmp_path):
    text = A.read_text(encoding="utf-8-sig")
    row = "IUOE,IA,Clinton,highway,Local 234,Likely,,,2026,\n"
    out = tmp_path / "assignments.csv"
    out.write_text(text + ("" if text.endswith("\n") else "\n") + row, encoding="utf-8")
    errs = validate(out, L, C)
    assert any("IA/Clinton" in e and "no effect" in e for e in errs), errs
