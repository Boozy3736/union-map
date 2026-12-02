from helpers import county_at, load


def test_county_counts():
    fc = load("site/data/counties.geojson")
    assert sum(f["properties"]["state"] == "IL" for f in fc["features"]) == 102
    assert sum(f["properties"]["state"] == "IA" for f in fc["features"]) == 99


def test_known_points_in_counties():
    assert county_at(-90.515, 41.507) == ("IL", "Rock Island")  # Moline
    assert county_at(-90.577, 41.524) == ("IA", "Scott")  # Davenport
    assert county_at(-93.609, 41.586) == ("IA", "Polk")  # Des Moines


def test_census_county_names():
    names = {f["properties"]["county"] for f in load("site/data/counties.geojson")["features"]}
    assert {"De Witt", "DeKalb", "St. Clair", "Jo Daviess", "LaSalle", "McHenry", "O'Brien"} <= names


def test_townships_present():
    t = load("site/data/il_townships.geojson")
    names = {(f["properties"]["county"], f["properties"]["township"]) for f in t["features"]}
    assert ("Woodford", "Minonk") in names and ("Henry", "Annawan") in names
