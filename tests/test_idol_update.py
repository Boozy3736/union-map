import json
import shutil
from pathlib import Path

import pytest

from tools.idol import update

FX = Path(__file__).resolve().parent / "fixtures" / "idol"
LIST = json.loads((FX / "list.model.json").read_text(encoding="utf-8"))
RI_TEXT = (FX / "Rock_Island.txt").read_text(encoding="utf-8", errors="replace")
HENRY_TEXT = (FX / "Henry.txt").read_text(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent


def make_list(folder="20261118", drop=None):
    d = json.loads(json.dumps(LIST))
    items = []
    for it in d["filterItems"]:
        if it["title"] == drop:
            continue
        it["url"] = it["url"].replace("20261118", folder)
        items.append(it)
    d["filterItems"] = items
    return d


class Fake:
    """Serves the list JSON and fake PDF bytes; pdftotext maps bytes back to fixture text."""

    def __init__(self, folder="20261118", drop=None, texts=None):
        self.list = make_list(folder, drop)
        self.texts = texts or {}
        self.folder = folder

    def fetch(self, url):
        if url == update.LIST_URL:
            return json.dumps(self.list).encode()
        county = url.rsplit("/", 1)[1].removesuffix(".pdf").replace("%20", " ")
        return f"{self.folder}|{county}".encode()

    def pdftotext(self, data):
        folder, county = data.decode().split("|")
        if county in self.texts:
            return self.texts[county]
        base = HENRY_TEXT if county == "Henry" else RI_TEXT
        return base


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    shutil.copy(ROOT / "site" / "data" / "counties.geojson", d / "counties.geojson")
    return d


def run(data_dir, fake):
    return update.run(data_dir, fetch=fake.fetch, pdftotext=fake.pdftotext)


def test_parse_list_maps_census_names():
    idx = update.parse_list(LIST)
    assert idx["folder"] == "20261118"
    assert len(idx["pdfs"]) == 102
    assert "De Witt" in idx["pdfs"] and "Dewitt" not in idx["pdfs"]
    assert idx["pdfs"]["Rock Island"].startswith("https://labor.illinois.gov/content/dam/")


def test_new_posting_publishes(data_dir):
    res = run(data_dir, Fake())
    assert res["published"] and res["changed"]
    rates = json.loads((data_dir / "il_rates.json").read_text())
    assert rates["posted"] == "2026-11-18" and rates["folder"] == "20261118"
    assert len(rates["counties"]) == 102
    assert "rows" not in rates["counties"]["Rock Island"]  # index stays small
    ri = json.loads((data_dir / "rates" / "Rock Island.json").read_text())
    assert any(r["trade"] == "CARPENTER" for r in ri["rows"])
    assert "OPERATING ENGINEERS (EAST)" in rates["counties"]["Henry"]["regions"]
    assert (data_dir.parent / "archive" / "2026-11-18.json").exists()
    st = json.loads((data_dir / "rates_status.json").read_text())
    assert st["published_folder"] == st["latest_index_folder"] == "20261118"


def test_no_change_no_write(data_dir):
    run(data_dir, Fake())
    before = (data_dir / "il_rates.json").read_bytes()
    res = run(data_dir, Fake())
    assert res["changed"] is False and res["published"] is False
    assert (data_dir / "il_rates.json").read_bytes() == before


def test_missing_county_blocks_publish(data_dir):
    run(data_dir, Fake())
    before = (data_dir / "il_rates.json").read_bytes()
    res = run(data_dir, Fake(folder="20270101", drop="Knox"))
    assert res["published"] is False
    assert (data_dir / "il_rates.json").read_bytes() == before
    assert any("Knox" in i for i in res["issues"])
    st = json.loads((data_dir / "rates_status.json").read_text())
    assert st["latest_index_folder"] == "20270101" and st["published_folder"] == "20261118"


def test_garbled_pdf_blocks_publish(data_dir):
    run(data_dir, Fake())
    res = run(data_dir, Fake(folder="20270101", texts={"Peoria": "garbage %PDF stream"}))
    assert res["published"] is False
    assert any("Peoria" in i for i in res["issues"])


def test_region_text_change_opens_issue(data_dir):
    run(data_dir, Fake())
    changed = HENRY_TEXT.replace("divided by highway 82", "divided by highway 78")
    res = run(data_dir, Fake(folder="20270101", texts={"Henry": changed.replace("11/18/2026", "01/01/2027")}))
    assert res["published"] is True
    assert any("Henry" in i and "region" in i.lower() for i in res["issues"])
    rates = json.loads((data_dir / "il_rates.json").read_text())
    assert "Henry" in rates["regions_changed"]


def test_issue_file_written(data_dir, tmp_path):
    run(data_dir, Fake())
    res = run(data_dir, Fake(folder="20270101", drop="Knox"))
    assert res["issues"]
    out = update.write_issue(res, tmp_path / "issues.md")
    assert "Knox" in out.read_text()


def test_parser_version_bump_republishes(data_dir, monkeypatch):
    run(data_dir, Fake())
    monkeypatch.setattr(update, "PARSER_VERSION", update.PARSER_VERSION + 1)
    res = run(data_dir, Fake())
    assert res["published"] is True
    assert json.loads((data_dir / "il_rates.json").read_text())["parser_version"] == update.PARSER_VERSION


def test_feed_failure_still_writes_issue(data_dir, tmp_path):
    def broken(url):
        raise RuntimeError("404 Not Found for list.model.json")
    issue = tmp_path / "issues.md"
    code = update.main(data_dir=data_dir, archive_dir=tmp_path / "arch", issue_path=issue, fetch=broken)
    assert code == 0
    text = issue.read_text()
    assert "NOT published" in text and "404" in text


def test_force_reparses_and_identical_output_changes_nothing(data_dir):
    run(data_dir, Fake())
    before = {p.name: p.read_bytes() for p in (data_dir / "rates").glob("*.json")}
    idx_before = json.loads((data_dir / "il_rates.json").read_text())
    res = update.run(data_dir, fetch=Fake().fetch, pdftotext=Fake().pdftotext, force=True)
    assert res["published"] is True
    after = {p.name: p.read_bytes() for p in (data_dir / "rates").glob("*.json")}
    assert after == before
    assert json.loads((data_dir / "il_rates.json").read_text()) == idx_before


def test_output_files_use_lf_line_endings(data_dir):
    run(data_dir, Fake())
    for p in [data_dir / "il_rates.json", data_dir / "rates_status.json", *(data_dir / "rates").glob("*.json")]:
        assert b"\r\n" not in p.read_bytes(), p.name
