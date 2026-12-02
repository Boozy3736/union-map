import itertools
import json

import pytest
from shapely.geometry import Point, shape

from helpers import DATA

SPECIAL = json.loads((DATA / "special_areas.geojson").read_text(encoding="utf-8"))
WAGE = json.loads((DATA / "wage_regions.geojson").read_text(encoding="utf-8"))


def union_hits(lon, lat, union, mode=None):
    p = Point(lon, lat)
    return sorted(f["properties"]["local"] for f in SPECIAL["features"]
                  if f["properties"]["union"] == union and (mode is None or f["properties"]["mode"] in (mode, "both"))
                  and shape(f["geometry"]).contains(p))


def wage_region(lon, lat, county, group):
    p = Point(lon, lat)
    hits = [f["properties"]["region"] for f in WAGE["features"]
            if f["properties"]["county"] == county and f["properties"]["trade_group"] == group and shape(f["geometry"]).contains(p)]
    assert len(hits) <= 1, hits
    return hits[0] if hits else None


def test_local150_districts_included():
    assert union_hits(-90.515, 41.507, "IUOE") == ["Local 150 – District 8"]


def test_mercer_cement_mason_split():
    se_of_aledo = (-90.66, 41.13)
    assert union_hits(*se_of_aledo, "OPCMIA", "building") == ["Local 18 / Area 12"]
    assert union_hits(*se_of_aledo, "OPCMIA", "highway") == ["Local 18 / Area 206"]
    assert union_hits(-90.90, 41.25, "OPCMIA", "building") == []  # NW Mercer -> county row (544)


def test_stark_laborers_east_half():
    assert union_hits(-89.656, 41.177, "LIUNA") == ["Local 996"]  # Bradford
    assert union_hits(-89.865, 41.093, "LIUNA") == []  # Toulon -> county row (538)


def test_east_peoria_laborers():
    assert union_hits(-89.58, 40.666, "LIUNA") == ["Local 165"]
    assert wage_region(-89.58, 40.666, "Tazewell", "LABORER") == "NW"
    assert wage_region(-89.48, 40.55, "Tazewell", "LABORER") == "SE"  # Morton


def test_henry_operating_engineers():
    assert wage_region(-90.154, 41.448, "Henry", "OPERATING ENGINEER") == "W"  # Geneseo excluded from E
    assert wage_region(-89.925, 41.245, "Henry", "OPERATING ENGINEER") == "E"  # Kewanee
    assert wage_region(-90.381, 41.354, "Henry", "OPERATING ENGINEER") == "W"  # Orion


def test_woodford_cement_masons():
    assert wage_region(-89.034, 40.904, "Woodford", "CEMENT MASON") == "NE"  # Minonk
    assert wage_region(-89.53, 40.82, "Woodford", "CEMENT MASON") == "NW"  # Spring Bay
    assert wage_region(-89.016, 40.739, "Woodford", "CEMENT MASON") == "SE"  # El Paso
    assert wage_region(-89.205, 40.617, "Woodford", "CEMENT MASON") == "NW"  # Congerville


def test_ogle_carpenters():
    assert wage_region(-89.255, 42.127, "Ogle", "CARPENTER") == "N"  # Byron
    assert wage_region(-89.332, 42.015, "Ogle", "CARPENTER") == "S"  # Oregon


def test_putnam_operating_engineers():
    assert wage_region(-89.30, 41.20, "Putnam", "OPERATING ENGINEER") == "E"  # east of river
    assert wage_region(-89.42, 41.19, "Putnam", "OPERATING ENGINEER") == "W"


def test_whiteside_operating_engineers():
    assert wage_region(-89.965, 41.81, "Whiteside", "OPERATING ENGINEER") == "W"  # Morrison
    assert wage_region(-89.70, 41.79, "Whiteside", "OPERATING ENGINEER") == "E"  # Sterling


def test_wage_features_carry_definition_provenance():
    for f in WAGE["features"]:
        p = f["properties"]
        assert p["confidence"] == "Approximate" and p["method"] == "drawn"
        assert p["definition_key"] and p["drawn_from"]


def test_no_overlaps_within_county_and_group():
    groups = {}
    for f in WAGE["features"]:
        p = f["properties"]
        groups.setdefault((p["county"], p["trade_group"]), []).append(shape(f["geometry"]))
    for key, geoms in groups.items():
        for a, b in itertools.combinations(geoms, 2):
            assert a.intersection(b).area < 0.01 * min(a.area, b.area), key
