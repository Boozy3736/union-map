import itertools
import json

import pytest
from shapely.geometry import Point, shape

from helpers import DATA, county_at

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


SHADE = json.loads((DATA / "shade_remainders.geojson").read_text(encoding="utf-8"))
COUNTIES = {(f["properties"]["state"], f["properties"]["county"]): shape(f["geometry"])
            for f in json.loads((DATA / "counties.geojson").read_text(encoding="utf-8"))["features"]}


def remainder(union, mode, state, county):
    hits = [f for f in SHADE["features"] if f["properties"] == {"union": union, "mode": mode, "state": state, "county": county}]
    assert len(hits) <= 1
    return shape(hits[0]["geometry"]) if hits else None


def test_shade_remainder_partial_county():
    r = remainder("IUOE", "building", "IL", "Henry")
    frac = r.area / COUNTIES[("IL", "Henry")].area
    assert 0.35 < frac < 0.65, frac
    assert r.contains(Point(-89.925, 41.245))  # Kewanee is outside Local 150


def test_shade_remainder_fully_covered_county_is_empty():
    r = remainder("IUOE", "building", "IL", "Rock Island")
    assert r is not None and r.area < 0.001 * COUNTIES[("IL", "Rock Island")].area


def test_shade_remainder_mode_specific():
    assert remainder("OPCMIA", "highway", "IL", "Montgomery") is not None
    assert remainder("OPCMIA", "building", "IL", "Montgomery") is None  # no building special area there


def test_special_area_locals_exist_in_locals_csv():
    from tools.validate_data import read_csv
    known = {(r["union"], r["local"]) for r in read_csv(DATA / "locals.csv")}
    bad = {(f["properties"]["union"], f["properties"]["local"]) for f in SPECIAL["features"]} - known
    assert not bad, bad


# ---- Local 18 rate sheets 2026 (Areas 12, 158, 206, 544) ----
def test_area158_woodford_north_of_116_east_of_tripoint():
    assert union_hits(-89.034, 40.904, "OPCMIA", "building") == ["Local 18 / Area 158"]  # Minonk
    assert union_hits(-89.53, 40.82, "OPCMIA", "building") == ["Local 18 / Area 12"]  # Spring Bay
    assert union_hits(-89.016, 40.739, "OPCMIA", "building") == []  # El Paso: county row (152)


def test_area158_livingston_and_marshall():
    assert union_hits(-88.425, 41.093, "OPCMIA", "highway") == ["Local 18 / Area 158"]  # Dwight
    assert union_hits(-88.63, 40.88, "OPCMIA", "building") == ["Local 18 / Area 158"]  # Pontiac
    assert union_hits(-89.05, 41.05, "OPCMIA", "building") == ["Local 18 / Area 158"]  # Wenona
    assert union_hits(-89.356, 41.112, "OPCMIA", "building") == []  # Henry (city): county row (12)


def test_fulton_highway_206_northwest_only():
    assert union_hits(-90.434, 40.663, "OPCMIA", "highway") == ["Local 18 / Area 206"]  # Avon
    assert county_at(-89.95, 40.62) == ("IL", "Fulton")
    assert union_hits(-89.95, 40.62, "OPCMIA", "highway") == []  # NE Fulton, north of Rt 9 but east of Rt 78: county row (12)


def test_henderson_544_is_highway_only():
    assert union_hits(-90.947, 40.932, "OPCMIA", "highway") == ["Local 18 / Area 544"]  # Oquawka
    assert union_hits(-90.947, 40.932, "OPCMIA", "building") == []


# ---- Carpenters rate sheets 2026 (MACRC Locals 4, 790, 792, 308, 1260) ----
def test_carpenters_lee_west_of_brooklyn_road_is_790_building():
    assert union_hits(-89.33, 41.71, "UBC", "building") == ["Local 790"]  # Amboy
    assert union_hits(-88.98, 41.69, "UBC", "building") == []  # Paw Paw, east of Brooklyn Rd: county row


def test_carpenters_ogle_highway_north_is_792():
    assert union_hits(-89.255, 42.127, "UBC", "highway") == ["Local 792"]  # Byron
    assert union_hits(-89.332, 42.015, "UBC", "highway") == []  # Oregon: county row (790)


def test_carpenters_louisa_north_of_iowa_river_is_local4_building():
    assert county_at(-91.19, 41.27) == ("IA", "Louisa")
    assert union_hits(-91.19, 41.27, "UBC", "building") == ["Local 4"]  # Grandview, north of the Iowa River
    assert county_at(-91.25, 41.10) == ("IA", "Louisa")
    assert union_hits(-91.25, 41.10, "UBC", "building") == []  # Morning Sun area, south of the river
