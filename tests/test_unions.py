import json

from helpers import DATA
from tools.unions import load_unions, idol_groups
from tools.idol.parse import trade_group
from tools.validate_data import validate

A, L, C = DATA / "assignments.csv", DATA / "locals.csv", DATA / "counties.geojson"


def test_load_unions_from_data_file():
    us = load_unions()
    assert [u["key"] for u in us] == ["IUOE", "LIUNA", "UBC", "OPCMIA"]
    assert idol_groups(us) == ["OPERATING ENGINEER", "LABORER", "CARPENTER", "CEMENT MASON"]


def _unions_with(tmp_path, extra):
    p = tmp_path / "unions.json"
    p.write_text(json.dumps(load_unions() + [extra]), encoding="utf-8")
    return p


def test_new_partial_union_needs_no_rows(tmp_path):
    u = _unions_with(tmp_path, {"key": "IBEW", "name": "Electricians", "idol_trade": "ELECTRICIAN", "all_counties": False})
    assert validate(A, L, C, unions=u) == []


def test_new_full_coverage_union_reports_missing_counties(tmp_path):
    u = _unions_with(tmp_path, {"key": "IBEW", "name": "Electricians", "idol_trade": "ELECTRICIAN", "all_counties": True})
    errs = validate(A, L, C, unions=u)
    assert any("IL/Knox IBEW" in e for e in errs)


def test_rows_for_a_union_not_in_unions_json_are_rejected(tmp_path):
    p = tmp_path / "unions.json"
    p.write_text(json.dumps([u for u in load_unions() if u["key"] != "UBC"]), encoding="utf-8")
    assert any("unknown union 'UBC'" in e for e in validate(A, L, C, unions=p))


def test_trade_group_uses_configured_trades():
    assert trade_group("ELECTRICIAN", ["ELECTRICIAN", "LABORER"]) == "ELECTRICIAN"
    assert trade_group("ELECTRICIAN") is None  # default list = unions.json trades
    assert trade_group("LABORER, SKILLED") == "LABORER"
