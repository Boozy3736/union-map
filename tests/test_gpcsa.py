"""GPCSA jurisdiction maps -> union rows and split areas. Facts checked by eye against the map images."""
import json
from functools import lru_cache

import pytest
from shapely.geometry import Point, shape

from helpers import DATA
from tools import gpcsa


@lru_cache(maxsize=1)
def built():
    return gpcsa.build()


def rows_for(union, county):
    return sorted((r["local"], r["confidence"]) for r in built()["rows"] if r["union"] == union and r["county"] == county)


def areas_at(union, lon, lat):
    p = Point(lon, lat)
    return sorted(f["properties"]["local"] for f in built()["areas"]
                  if f["properties"]["union"] == union and shape(f["geometry"]).contains(p))


def test_every_anchor_finds_its_own_area():
    for name, problems in built()["anchor_problems"].items():
        assert not problems, (name, problems)


def test_whole_county_rows():
    assert rows_for("T-ELECTRICIAN", "Peoria") == [("Local 34", "Likely")]
    assert rows_for("T-ELECTRICIAN", "Kankakee") == [("Local 176", "Likely")]
    assert rows_for("T-TRUCK-DRIVER", "Rock Island") == [("Local 371", "Likely")]
    assert rows_for("T-TRUCK-DRIVER", "Peoria") == [("Local 627", "Likely")]
    assert rows_for("T-PLUMBER", "Peoria") == [("Local 353 / Local 63", "Likely")]
    assert rows_for("T-PIPEFITTER", "Peoria") == [("Local 353 / Local 63", "Likely")]
    assert rows_for("T-PAINTER", "Madison") == [("Local 58", "Likely")]
    assert rows_for("T-ROOFER", "Lake") == [("Local 11", "Likely")]
    assert rows_for("T-MILLWRIGHT", "Henderson") == [("Local 2158", "Likely")]
    assert rows_for("T-BOILERMAKER", "Champaign") == [("Local 60", "Likely")]


def test_same_color_locals_kept_apart():
    # 649 (Greene/Jersey) and 702 (south) are both near-white on the electricians' map
    assert rows_for("T-ELECTRICIAN", "Greene") == [("Local 649", "Likely")]
    assert rows_for("T-ELECTRICIAN", "Franklin") == [("Local 702", "Likely")]
    # 145 (Rock Island) and 601 (Champaign) are both lavender
    assert rows_for("T-ELECTRICIAN", "Rock Island") == [("Local 145", "Likely")]
    assert rows_for("T-ELECTRICIAN", "Champaign") == [("Local 601", "Likely")]


def test_split_county_becomes_drawn_areas_not_rows():
    # Henry County on the electricians' map: 145 in the west, 176 in the east
    assert rows_for("T-ELECTRICIAN", "Henry") == []
    assert areas_at("T-ELECTRICIAN", -90.38, 41.35) == ["Local 145"]  # Orion area
    assert areas_at("T-ELECTRICIAN", -89.925, 41.245) == ["Local 176"]  # Kewanee


def test_split_areas_cover_their_county():
    cs = gpcsa.il_counties()
    by = {}
    for f in built()["areas"]:
        p = f["properties"]
        by.setdefault((p["union"], p["county"]), []).append(shape(f["geometry"]))
    from shapely.ops import unary_union
    for (union, county), gs in by.items():
        assert unary_union(gs).area >= 0.98 * cs[county].area, (union, county)


def test_rows_are_illinois_only_and_marked_from_gpcsa():
    rows = built()["rows"]
    assert rows and all(r["state"] == "IL" and r["mode"] == "both" for r in rows)
    assert all("gpcsa.org" in r["source"] for r in rows)
    assert all(r["confidence"] == "Likely" for r in rows)


def test_targets_are_known_unions_with_jurisdiction():
    unions = {u["key"]: u for u in json.loads((DATA / "unions.json").read_text(encoding="utf-8"))}
    spec = json.loads((gpcsa.ROOT / "tools" / "gpcsa_maps.json").read_text(encoding="utf-8"))
    for m in spec["maps"].values():
        for t in m["targets"]:
            assert t in unions and unions[t].get("jurisdiction") is not False, t
