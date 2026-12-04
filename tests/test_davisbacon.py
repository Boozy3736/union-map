"""Davis-Bacon wage determinations from SAM.gov: parsing and the updater."""
import json
from pathlib import Path

import pytest

from tools.sam.parse import parse_wd, title_counties

FX = Path(__file__).resolve().parent / "fixtures" / "sam"


def wd(n):
    return parse_wd((FX / f"{n}.txt").read_text(encoding="utf-8"))


def row(d, starts):
    hits = [r for r in d["rows"] if r["title"].startswith(starts)]
    assert hits, [r["title"][:40] for r in d["rows"]][:20]
    return hits[0]


def test_header():
    d = wd("IA20260001")
    assert d["number"] == "IA20260001" and d["published"] == "2026-10-29"
    assert d["types"] == ["Heavy", "Highway"]
    assert d["counties"] == ["Scott"]
    assert d["modification"] == 3


def test_simple_rows_with_source():
    d = wd("IA20260001")
    r = row(d, "CARPENTER")
    assert (r["rate"], r["fringe"], r["source"], r["effective"]) == (34.67, "31.94", "CARP0004-006", "2025-01-01")
    assert row(d, "MILLWRIGHT")["rate"] == 39.31


def test_grouped_classes_get_their_group_name():
    d = wd("IA20260016")
    t = [r["title"] for r in d["rows"] if "CLASS" in r["title"].upper()]
    assert t[:3] == ["Power equipment operators: CLASS 1", "Power equipment operators: CLASS 2", "Power equipment operators: CLASS 3"], t


def test_wrapped_operator_title():
    d = wd("IA20260073")
    assert row(d, "POWER EQUIPMENT OPERATOR: BOBCAT/SKID STEER/SKID LOADER")["rate"] == 37.80


def test_wrapped_titles_join_and_notes_with_dollars_are_not_rates():
    d = wd("IL20260012")
    r = row(d, "CARPENTER (HENRY AND ROCK ISLAND COUNTIES)")
    assert (r["rate"], r["fringe"]) == (40.00, "36.45")
    assert all(r["rate"] > 13 for r in d["rows"])  # "$.50 PER HOUR" notes never become rows
    assert any("WHITESIDE (EASTERN HALF)" in r["title"] for r in d["rows"])


def test_multi_county_header_and_scope():
    d = wd("IL20260001")
    assert {"DeKalb", "LaSalle", "Rock Island", "Woodford"} <= set(d["counties"])
    assert "Excludes Landscape projects" in d["scope"]
    d20 = wd("IL20260020")
    assert d20["types"] == ["Building", "Heavy", "Highway", "Residential"]
    assert d20["scope"].startswith("Landscaping work")


@pytest.mark.parametrize("n", ["IA20260001", "IA20260002", "IA20260073", "IL20260001", "IL20260012", "IL20260018", "IL20260019", "IL20260020"])
def test_every_fixture_parses_rows(n):
    d = wd(n)
    assert len(d["rows"]) >= 3
    assert all(r["rate"] > 0 and r["title"] for r in d["rows"])


def test_title_counties():
    names = ["Henry", "Rock Island", "Bureau", "Whiteside", "Winnebago", "Lee"]
    assert title_counties("CARPENTER (HENRY AND ROCK ISLAND COUNTIES)", names) == ["Henry", "Rock Island"]
    assert title_counties("CARPENTER (BUREAU COUNTY)", names) == ["Bureau"]
    assert title_counties("ELECTRICIAN", names) == []


# ---------------- updater ----------------
import shutil

from tools.sam import update

FIXDOCS = {p.stem: p.read_text(encoding="utf-8") for p in FX.glob("*.txt")}


def meta(num, rev, types, state, counties):
    return {"fullReferenceNumber": num, "revisionNumber": rev, "isActive": True, "type": {"code": "DBA"},
            "constructionTypes": types, "modifiedDate": "2026-12-03T00:00:00-05:00",
            "location": {"state": {"code": state, "counties": [{"value": c} for c in counties]}}}


class FakeSam:
    def __init__(self, il, ia, docs=None):
        self.results = {"Illinois": il, "Iowa": ia}
        self.docs = docs or {}
        self.doc_calls = []

    def search(self, state_name):
        return self.results[state_name]

    def doc(self, num, rev):
        self.doc_calls.append((num, rev))
        return self.docs.get(num, FIXDOCS.get(num, FIXDOCS["IA20260073"]))


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    shutil.copy(FX.parent.parent.parent / "site" / "data" / "counties.geojson", d / "counties.geojson")
    return d


def all_counties(data_dir, st):
    fc = json.loads((data_dir / "counties.geojson").read_text(encoding="utf-8"))
    return [f["properties"]["county"].replace("DeKalb", "De Kalb") for f in fc["features"] if f["properties"]["state"] == st]


def full_fake(data_dir, rev=1):
    il = all_counties(data_dir, "IL")
    ia = all_counties(data_dir, "IA")
    return FakeSam(
        il=[meta("IL20260001", rev, ["Building"], "IL", il), meta("IL20260012", rev, ["Heavy", "Highway"], "IL", il),
            meta("IL20260048", rev, ["Residential"], "IL", ["Rock Island"])],
        ia=[meta("IA20260073", rev, ["Building"], "IA", ia), meta("IA20260001", rev, ["Heavy", "Highway"], "IA", ia)])


def test_publishes_index_and_files(data_dir):
    fake = full_fake(data_dir)
    res = update.run(data_dir, search=fake.search, fetch_doc=fake.doc)
    assert res["published"] and not res["issues"]
    idx = json.loads((data_dir / "db" / "index.json").read_text(encoding="utf-8"))
    assert idx["counties"]["IL|Rock Island"] == {"Building": ["IL20260001"], "Heavy": ["IL20260012"], "Highway": ["IL20260012"]}
    assert idx["counties"]["IL|DeKalb"]["Building"] == ["IL20260001"]  # "De Kalb" from SAM.gov normalized
    assert (data_dir / "db" / "IL20260001.json").exists()
    assert not (data_dir / "db" / "IL20260048.json").exists()  # residential-only: skipped
    wd = json.loads((data_dir / "db" / "IL20260012.json").read_text(encoding="utf-8"))
    assert wd["rows"] and wd["url"] == "https://sam.gov/wage-determination/IL20260012/1"


def test_unchanged_revisions_are_not_downloaded_again(data_dir):
    update.run(data_dir, search=full_fake(data_dir).search, fetch_doc=full_fake(data_dir).doc)
    fake = full_fake(data_dir)
    res = update.run(data_dir, search=fake.search, fetch_doc=fake.doc)
    assert fake.doc_calls == [] and res["changed"] is False


def test_new_revision_is_downloaded(data_dir):
    update.run(data_dir, search=full_fake(data_dir).search, fetch_doc=full_fake(data_dir).doc)
    fake = full_fake(data_dir, rev=2)
    res = update.run(data_dir, search=fake.search, fetch_doc=fake.doc)
    assert res["published"] and len(fake.doc_calls) == 4


def test_missing_county_coverage_blocks_publish(data_dir):
    update.run(data_dir, search=full_fake(data_dir).search, fetch_doc=full_fake(data_dir).doc)
    before = (data_dir / "db" / "index.json").read_bytes()
    fake = full_fake(data_dir, rev=2)
    fake.results["Iowa"] = [fake.results["Iowa"][1]]  # no Iowa building determinations at all
    res = update.run(data_dir, search=fake.search, fetch_doc=fake.doc)
    assert res["published"] is False and any("Building" in i and "IA" in i for i in res["issues"])
    assert (data_dir / "db" / "index.json").read_bytes() == before


def test_unreadable_document_blocks_publish(data_dir):
    fake = full_fake(data_dir)
    fake.docs["IL20260012"] = "garbage"
    res = update.run(data_dir, search=fake.search, fetch_doc=fake.doc)
    assert res["published"] is False and any("IL20260012" in i for i in res["issues"])


def test_long_equipment_list_titles_keep_their_start():
    d = wd("IA20260001")
    hv = [r["title"] for r in d["rows"] if "HYDRO-VAC" in r["title"]]
    assert hv and all(t.upper().startswith(("POWER EQUIPMENT OPERATOR", "OPERATOR", "GROUP")) for t in hv), [t[:60] for t in hv]


def test_parser_version_bump_redownloads_everything(data_dir, monkeypatch):
    update.run(data_dir, search=full_fake(data_dir).search, fetch_doc=full_fake(data_dir).doc)
    monkeypatch.setattr(update, "PARSER_VERSION", update.PARSER_VERSION + 1)
    fake = full_fake(data_dir)
    res = update.run(data_dir, search=fake.search, fetch_doc=fake.doc)
    assert res["published"] and len(fake.doc_calls) == 4
    assert json.loads((data_dir / "db" / "index.json").read_text())["parser_version"] == update.PARSER_VERSION


HEAD = "General Decision Number: XX20260099 01/02/2026\n\nConstruction Types: Building\n\n{counties}\n\nModification Number     Publication Date\n          0             01/02/2026\n"


def test_single_county_list_stops_before_scope_text():
    h = parse_wd(HEAD.format(counties="Counties: Illinois Counties of \nSangamon\n\n\nBUILDING CONSTRUCTION PROJECTS \n\n"
                                      "RESIDENTIAL CONSTRUCTION PROJECTS (consisting of single family homes and apartments up\nto and  including 4 stories)"))
    assert h["counties"] == ["Sangamon"]
    assert h["scope"].startswith("BUILDING CONSTRUCTION PROJECTS") and h["scope"].endswith("4 stories)")


def test_county_name_wrapped_after_and():
    h = parse_wd(HEAD.format(counties="Counties: Iowa Counties of \nHenry, Jackson, Jefferson, Keokuk, \nLouisa, Mahaska, Monroe, Tama and Van \nBuren"))
    assert h["counties"][-2:] == ["Tama", "Van Buren"] and h["scope"] == ""
