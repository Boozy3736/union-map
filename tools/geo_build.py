"""Build county (IL+IA) and IL township GeoJSON from Census cartographic boundary files."""
import io
import json
import zipfile
from pathlib import Path

import requests
import shapefile
from shapely.geometry import mapping, shape

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "cache"
BASE = "https://www2.census.gov/geo/tiger/GENZ2024/shp/"
STATES = {"17": "IL", "19": "IA"}
TOLERANCE = 0.0005  # degrees (~50 m)


def _download(name):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if not path.exists():
        r = requests.get(BASE + name, timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
    return path


def _read(zip_path):
    z = zipfile.ZipFile(zip_path)
    stem = Path(zip_path).stem
    files = {ext: io.BytesIO(z.read(f"{stem}.{ext}")) for ext in ("shp", "shx", "dbf")}
    return shapefile.Reader(shp=files["shp"], shx=files["shx"], dbf=files["dbf"], encoding="latin-1")


def _round(obj, nd=5):
    if isinstance(obj, (list, tuple)):
        if obj and isinstance(obj[0], (int, float)):
            return [round(v, nd) for v in obj]
        return [_round(o, nd) for o in obj]
    return obj


def _feature(geom, props):
    g = shape(geom).simplify(TOLERANCE, preserve_topology=True)
    m = mapping(g)
    return {"type": "Feature", "properties": props, "geometry": {"type": m["type"], "coordinates": _round(m["coordinates"])}}


def _write(path, features):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")), encoding="utf-8")


def build(out_dir: Path) -> None:
    counties = _read(_download("cb_2024_us_county_500k.zip"))
    county_names = {}
    feats = []
    for sr in counties.iterShapeRecords():
        rec = sr.record.as_dict()
        st = rec["STATEFP"]
        if st not in STATES:
            continue
        county_names[(st, rec["COUNTYFP"])] = rec["NAME"]
        feats.append(_feature(sr.shape.__geo_interface__, {"state": STATES[st], "county": rec["NAME"], "fips": rec["GEOID"]}))
    _write(out_dir / "counties.geojson", feats)

    cousub = _read(_download("cb_2024_17_cousub_500k.zip"))
    tfeats = []
    for sr in cousub.iterShapeRecords():
        rec = sr.record.as_dict()
        tfeats.append(_feature(sr.shape.__geo_interface__, {"county": county_names[("17", rec["COUNTYFP"])], "township": rec["NAME"]}))
    _write(out_dir / "il_townships.geojson", tfeats)


if __name__ == "__main__":
    build(ROOT / "site" / "data")
