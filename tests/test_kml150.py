from pathlib import Path

from shapely.geometry import Point, shape

from tools.kml150 import kml_to_features

SRC = Path(__file__).resolve().parent.parent / "sources" / "local150"
FEATS = kml_to_features(sorted(SRC.glob("D*.kml")))


def districts_at(lon, lat):
    p = Point(lon, lat)
    return [f["properties"]["local"] for f in FEATS if shape(f["geometry"]).contains(p)]


def test_eight_districts():
    assert len(FEATS) == 8
    p = FEATS[0]["properties"]
    assert p == {"union": "IUOE", "mode": "both", "local": "Local 150 – District 1", "confidence": "Confirmed",
                 "note": "", "source": "https://www.asiplocal150.org/Content/LocationDistrict.aspx"}


def test_quad_cities_in_district_8():
    assert districts_at(-90.515, 41.507) == ["Local 150 – District 8"]  # Moline
    assert districts_at(-90.577, 41.524) == ["Local 150 – District 8"]  # Davenport


def test_des_moines_outside():
    assert districts_at(-93.609, 41.586) == []


def test_chicago_in_exactly_one():
    assert len(districts_at(-87.63, 41.88)) == 1
