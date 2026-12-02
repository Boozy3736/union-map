from pathlib import Path

import pytest

from tools.idol.parse import parse_county, trade_group

FX = Path(__file__).resolve().parent / "fixtures" / "idol"
ALL = sorted(FX.glob("*.txt"))


def fx(name):
    return parse_county((FX / f"{name}.txt").read_text(encoding="utf-8", errors="replace"))


def rows(r, **kw):
    return [x for x in r["rows"] if all(x[k] == v for k, v in kw.items())]


def one(r, **kw):
    hits = rows(r, **kw)
    assert len(hits) == 1, hits
    return hits[0]


def test_rock_island_carpenter_foreman_present_other_blank():
    row = one(fx("Rock_Island"), trade="CARPENTER", type="BLD")
    assert (row["region"], row["cls"], row["base"], row["foreman"], row["ot_mf"], row["hw"], row["pension"],
            row["vac"], row["trng"], row["other_ins"], row["add_ot_15"], row["add_ot_20"]) == \
        ("All", None, 35.25, 37.01, 1.5, 11.39, 18.18, 0.00, 0.88, None, 0.00, 0.00)


def test_foreman_blank_other_present():
    row = one(fx("Rock_Island"), trade="CERAMIC TILE FINISHER", type="BLD")
    assert (row["base"], row["foreman"], row["ot_mf"], row["ot_hol"], row["hw"], row["other_ins"], row["add_ot_20"]) == \
        (29.52, None, 1.5, 2.0, 12.75, 0.25, 0.00)


def test_rock_island_laborer_classes():
    r = fx("Rock_Island")
    assert [x["cls"] for x in rows(r, trade="LABORER", type="BLD")] == ["1", "2", "3"]
    assert one(r, trade="LABORER", type="HWY", cls="3")["base"] == 37.94


def test_henry_oe_regions_and_values():
    r = fx("Henry")
    assert {x["region"] for x in rows(r, trade="OPERATING ENGINEER")} == {"E", "W"}
    assert one(r, trade="OPERATING ENGINEER", region="E", type="HWY", cls="3")["ot_hol"] == 1.5
    assert one(r, trade="OPERATING ENGINEER", region="W", type="BLD", cls="10")["base"] == 44.00


def test_henry_region_definition():
    defs = fx("Henry")["regions"]
    assert "highway 82" in defs["OPERATING ENGINEERS (EAST)"]
    assert defs["ELECTRICIANS AND ELECTRONIC SYSTEMS TECHNICIAN (NW)"].endswith("Weller Townships.")


def test_bond_unparenthesized_definition_kept_whole():
    defs = fx("Bond")["regions"]
    key = next(k for k in defs if k.startswith("LABORERS and ASBESTOS"))
    assert "Commencing at the Northwest Corner of Bond County" in defs[key]


def test_madison_laborer_regions():
    r = fx("Madison")
    assert {x["region"] for x in rows(r, trade="LABORER")} == {"N", "NE", "NW", "S", "SE"}
    assert one(r, trade="LABORER", region="NW")["add_ot_20"] == 30.29


def test_woodford_cement_mason():
    assert one(fx("Woodford"), trade="CEMENT MASON", region="SE", type="HWY")["base"] == 40.61


def test_posted_date():
    assert fx("Rock_Island")["posted"] == "2026-11-18"


def test_class_text_present():
    assert any("OPERATING ENGINEERS" in k for k in fx("Henry")["class_text"])


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.stem)
def test_every_row_has_numbers(path):
    r = parse_county(path.read_text(encoding="utf-8", errors="replace"))
    assert len(r["rows"]) > 30
    assert all(x["base"] > 0 for x in r["rows"])
    for g in ("LABORER", "CARPENTER", "CEMENT MASON", "OPERATING ENGINEER"):
        assert any(trade_group(x["trade"]) == g for x in r["rows"]), g


def test_trade_group():
    assert trade_group("LABORER, SKILLED") == "LABORER"
    assert trade_group("OPERATING ENGINEER") == "OPERATING ENGINEER"
    assert trade_group("CEMENT MASON") == "CEMENT MASON"
    assert trade_group("CARPENTER") == "CARPENTER"
    assert trade_group("ELECTRICIAN") is None


def test_wrapped_trade_title_joined():
    r = fx("Cook")
    assert one(r, trade="COMMUNICATION ELECTRICIAN", type="BLD")["base"] == 53.64


def test_subregion_lines_stay_in_their_definition():
    defs = fx("Madison")["regions"]
    lab = defs["LABORERS and ASBESTOS ABATEMENT"]
    assert "NORTHWEST - All that part of Madison County" in lab and "SOUTH - All that part" in lab
    assert "NORTHWEST" not in defs and "SOUTH" not in defs


def test_mixed_case_heading_starts_definition():
    defs = fx("Clinton")["regions"]
    lab = defs["Laborers and Asbestos Abatement"]
    assert "SOUTHWEST - All that part of Clinton County" in lab
    assert "Laborers" not in defs["PLUMBERS & PIPEFITTERS (SOUTHWEST)"]


def test_definition_headings_accept_en_and_em_dashes():
    text = fx_text = (FX / "Henry.txt").read_text(encoding="utf-8", errors="replace")
    alt = text.replace("OPERATING ENGINEERS (EAST) - ", "OPERATING ENGINEERS (EAST) – ").replace("MILLWRIGHT (NORTH) - ", "MILLWRIGHT (NORTH) — ")
    assert parse_county(alt)["regions"] == parse_county(text)["regions"]
