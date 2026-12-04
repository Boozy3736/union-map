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


def _rows(union, state, county):
    from tools.validate_data import read_csv
    return sorted((r["mode"], r["local"], r["confidence"]) for r in read_csv(A)
                  if (r["union"], r["state"], r["county"]) == (union, state, county))


def test_local18_rate_sheets_2026_applied():
    assert _rows("OPCMIA", "IL", "Henry") == [("both", "Local 18 / Area 158", "Confirmed")]
    assert _rows("OPCMIA", "IL", "Stark") == [("both", "Local 18 / Area 158", "Confirmed")]
    assert _rows("OPCMIA", "IL", "Rock Island") == [("both", "Local 18 / Area 544", "Confirmed")]
    assert _rows("OPCMIA", "IA", "Scott") == [("both", "Local 18 / Area 544", "Confirmed")]
    for c in ("Cedar", "Louisa", "Muscatine", "Washington"):
        assert ("building", "Local 18 / Area 544", "Confirmed") in _rows("OPCMIA", "IA", c), c
        assert [m for m, *_ in _rows("OPCMIA", "IA", c)] == ["building", "highway"], c
    assert ("highway", "Local 18 / Area 12", "Confirmed") in _rows("OPCMIA", "IL", "Fulton")
    assert [l for m, l, c in _rows("OPCMIA", "IL", "Fulton") if m == "highway"] == ["Local 18 / Area 12"]


def test_carpenter_rate_sheets_2026_applied():
    for c in ("Benton", "Jones", "Linn", "Tama"):
        assert ("building", "Local 308", "Confirmed") in _rows("UBC", "IA", c), c
    for c in ("Cedar", "Iowa", "Johnson"):
        assert ("building", "Local 1260", "Confirmed") in _rows("UBC", "IA", c), c
    assert _rows("UBC", "IA", "Scott") == [("both", "Local 4", "Confirmed")]
    assert ("building", "Local 4", "Confirmed") in _rows("UBC", "IA", "Muscatine")
    assert ("highway", "Unknown", "Unknown") in _rows("UBC", "IA", "Muscatine")
    assert ("building", "Unknown", "Unknown") in _rows("UBC", "IL", "DeKalb")
    assert ("highway", "Local 790", "Confirmed") in _rows("UBC", "IL", "DeKalb")
    assert sorted(l for m, l, c in _rows("UBC", "IL", "Ogle") if m == "building") == ["Local 790", "Local 792"]
    assert ("both", "Local 538", "Confirmed") in _rows("LIUNA", "IL", "Stark")


def test_local18_plasterers_from_jurisdiction_maps():
    assert _rows("T-PLASTERER", "IL", "Peoria") == [("both", "Local 18", "Likely")]
    assert _rows("T-PLASTERER", "IA", "Scott") == [("both", "Local 18", "Likely")]
    assert _rows("T-PLASTERER", "IA", "Keokuk") == [("both", "Local 18", "Likely"), ("both", "Local 538", "Likely")]  # dual claimed
    assert _rows("T-PLASTERER", "IL", "Montgomery") == []  # H only on the map, no plastering
    assert _rows("T-PLASTERER", "IL", "Cook") == []


def test_cement_mason_dual_claim_noted():
    from tools.validate_data import read_csv
    notes = {r["county"]: r["note"] for r in read_csv(A)
             if (r["union"], r["state"], r["mode"]) == ("OPCMIA", "IA", "building") and r["county"] in ("Cedar", "Muscatine", "Washington")}
    assert len(notes) == 3 and all("dual claimed with Local 538" in n for n in notes.values())
