import json
from pathlib import Path

from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def features_at(fc, lon, lat):
    p = Point(lon, lat)
    return [f for f in fc["features"] if shape(f["geometry"]).contains(p)]


def county_at(lon, lat):
    hits = features_at(load("site/data/counties.geojson"), lon, lat)
    assert len(hits) == 1, hits and [h["properties"] for h in hits]
    p = hits[0]["properties"]
    return (p["state"], p["county"])
