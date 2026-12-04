"""Build split-county polygons from tools/split_specs.json.

Writes:
  site/data/special_areas.geojson  Local 150 districts + union split areas
  site/data/wage_regions.geojson   IDOL wage regions for split counties

Region shapes are boolean expressions evaluated inside one county:
  {"route": "IL 82", "side": "east"}       county pieces on one side of an OSM route
  {"line": [[lon,lat],...], "side": "east"} same, for a hand-drawn polyline
  {"osm_line": "file.json", "side": "north"} same, for ways saved in sources/osm/ (e.g. a river)
  {"lon_gt": x} {"lon_lt": x} {"lat_gt": y} {"lat_lt": y}   half-planes
  {"place": "East Peoria"}                 Census place boundary (IL)
  {"townships": ["Minonk"]}                Census county subdivisions (IL)
  {"townships_containing": [[lon,lat],..]} the townships holding these points
  {"water_component": [lon,lat], "water_fips": "19115", "water_name": "Iowa Riv"}
                                           county minus Census water (default Putnam IL), the piece holding the point
  {"county": true}                         the whole county
  {"and": [..]} {"or": [..]} {"minus": [a, b]}
  "rest"                                   county minus the group's other regions (wage specs only)
"""
import io
import json
import zipfile
from pathlib import Path

import shapefile
from shapely.geometry import LineString, MultiLineString, Point, box, mapping, shape
from shapely.ops import linemerge, nearest_points, split, unary_union

from tools.kml150 import kml_to_features

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
CACHE = ROOT / "sources" / "cache"
BIG = 5.0  # degrees, for half-planes


def _shp(zip_name):
    z = zipfile.ZipFile(CACHE / zip_name)
    stem = Path(zip_name).stem
    return shapefile.Reader(shp=io.BytesIO(z.read(stem + ".shp")), shx=io.BytesIO(z.read(stem + ".shx")),
                            dbf=io.BytesIO(z.read(stem + ".dbf")), encoding="latin-1")


class Ctx:
    def __init__(self):
        fc = json.loads((DATA / "counties.geojson").read_text(encoding="utf-8"))
        self.counties = {(f["properties"]["state"], f["properties"]["county"]): shape(f["geometry"]).buffer(0) for f in fc["features"]}
        tw = json.loads((DATA / "il_townships.geojson").read_text(encoding="utf-8"))
        self.townships = [(f["properties"]["county"], f["properties"]["township"], shape(f["geometry"]).buffer(0)) for f in tw["features"]]
        self._places = None
        self._routes = None
        self._water = None

    def places(self):
        if self._places is None:
            self._places = {}
            for sr in _shp("cb_2024_17_place_500k.zip").iterShapeRecords():
                self._places[sr.record.as_dict()["NAME"]] = shape(sr.shape.__geo_interface__).buffer(0)
        return self._places

    def route(self, name):
        if self._routes is None:
            self._routes = json.loads((ROOT / "sources" / "osm" / "routes.json").read_text(encoding="utf-8"))["elements"]
        kind, ref = name.split()
        network = {"IL": "US:IL", "US": "US:US"}[kind]
        lines = []
        for rel in self._routes:
            if rel["tags"].get("network") == network and rel["tags"].get("ref") == ref:
                for m in rel.get("members", []):
                    if m.get("type") == "way" and m.get("geometry"):
                        lines.append(LineString([(p["lon"], p["lat"]) for p in m["geometry"]]))
        if not lines:
            raise KeyError(f"route {name} not in sources/osm/routes.json")
        merged = linemerge(MultiLineString(lines))
        return merged

    def water(self, county_fips="17155", name=None):
        """Census AREAWATER polygons for one county (default Putnam IL), optionally only one named water body."""
        key = (county_fips, name)
        if self._water is None:
            self._water = {}
        if key not in self._water:
            polys = []
            for sr in _shp(f"tl_2024_{county_fips}_areawater.zip").iterShapeRecords():
                if name and sr.record.as_dict().get("FULLNAME") != name:
                    continue
                g = shape(sr.shape.__geo_interface__)
                if g.area > 5e-5 or name:
                    polys.append(g)
            self._water[key] = unary_union(polys)
        return self._water[key]


def _extend_dead_ends(line, county, reach=0.6, back=0.02):
    """Extend route ends that stop inside the county along their last stretch, so the line
    cuts the county completely. Ends that touch another part of the route are left alone."""
    parts = [p for p in getattr(line, "geoms", [line]) if p.geom_type == "LineString" and not p.is_empty]
    if not parts:
        return line
    out = []
    for i, ls in enumerate(parts):
        coords = list(ls.coords)
        others = unary_union([p for j, p in enumerate(parts) if j != i]) if len(parts) > 1 else None
        for at_start in (True, False):
            end = Point(coords[0] if at_start else coords[-1])
            if not county.buffer(-0.002).contains(end):
                continue
            if others is not None and others.distance(end) < 0.003:
                continue
            seq = coords if at_start else coords[::-1]
            ref = next((Point(c) for c in seq[1:] if Point(c).distance(end) >= back), Point(seq[-1]))
            dx, dy = end.x - ref.x, end.y - ref.y
            n = (dx * dx + dy * dy) ** 0.5 or 1.0
            far = (end.x + dx / n * reach, end.y + dy / n * reach)
            coords = [far] + coords if at_start else coords + [far]
        out.append(LineString(coords))
    return MultiLineString(out) if len(out) > 1 else out[0]


def _pieces(county, line):
    line = line.intersection(county.buffer(0.05))
    line = _extend_dead_ends(linemerge(line) if line.geom_type == "MultiLineString" else line, county)
    out = split(county, line)
    return [g for g in out.geoms if g.area > 0]


def _side_ok(piece, line, side):
    rp = piece.representative_point()
    near = nearest_points(line, rp)[0]
    return {"east": rp.x > near.x, "west": rp.x < near.x, "north": rp.y > near.y, "south": rp.y < near.y}[side]


def evaluate(expr, county, ctx: Ctx, siblings=None):
    if expr == "rest":
        others = unary_union(siblings or [])
        return county.difference(others)
    if "and" in expr:
        g = county
        for e in expr["and"]:
            g = g.intersection(evaluate(e, county, ctx, siblings))
        return g
    if "or" in expr:
        return unary_union([evaluate(e, county, ctx, siblings) for e in expr["or"]]).intersection(county)
    if "minus" in expr:
        a, b = expr["minus"]
        return evaluate(a, county, ctx, siblings).difference(evaluate(b, county, ctx, siblings))
    if expr.get("county"):
        return county
    if "route" in expr or "line" in expr or "osm_line" in expr:
        if "route" in expr:
            line = ctx.route(expr["route"])
        elif "osm_line" in expr:  # ways saved from OpenStreetMap, e.g. a river centerline
            els = json.loads((ROOT / "sources" / "osm" / expr["osm_line"]).read_text(encoding="utf-8"))["elements"]
            line = linemerge(MultiLineString([LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in els if e.get("geometry")]))
        else:
            line = LineString(expr["line"])
        pieces = [p for p in _pieces(county, line) if _side_ok(p, line, expr["side"])]
        return unary_union(pieces) if pieces else county.difference(county)
    for k, mk in (("lon_gt", lambda v: box(v, 30, v + BIG, 50)), ("lon_lt", lambda v: box(v - BIG, 30, v, 50)),
                  ("lat_gt", lambda v: box(-100, v, -80, v + BIG)), ("lat_lt", lambda v: box(-100, v - BIG, -80, v))):
        if k in expr:
            return county.intersection(mk(expr[k]))
    if "place" in expr:
        return ctx.places()[expr["place"]].intersection(county)
    if "townships" in expr:
        return unary_union([g for c, t, g in ctx.townships if t in expr["townships"] and g.intersects(county)]).intersection(county)
    if "townships_containing" in expr:
        pts = [Point(p) for p in expr["townships_containing"]]
        return unary_union([g for c, t, g in ctx.townships if any(g.contains(p) for p in pts)]).intersection(county)
    if "water_component" in expr:
        water = ctx.water(expr.get("water_fips", "17155"), expr.get("water_name"))
        land = county.difference(water.buffer(0.0005))
        p = Point(expr["water_component"])
        parts = getattr(land, "geoms", [land])
        hit = [g for g in parts if g.contains(p)]
        if not hit:
            raise ValueError(f"water_component point {p} not on land")
        return hit[0]
    raise ValueError(f"unknown expression {expr}")


def _feature(geom, props):
    geom = geom.buffer(0)
    m = mapping(geom.simplify(0.0003, preserve_topology=True))
    if m["type"] == "GeometryCollection":
        raise ValueError(f"empty/degenerate geometry for {props}")
    return {"type": "Feature", "properties": props, "geometry": m}


def build_splits(specs: list, ctx: Ctx, idol_regions: dict) -> tuple[list, list]:
    union_feats, wage_feats = [], []
    groups = {}
    for s in specs:
        county = ctx.counties[(s.get("state", "IL"), s["county"])]
        if s["kind"] == "union":
            geom = evaluate(s["shape"], county, ctx)
            union_feats.append(_feature(geom, {**s["props"], "source": s["props"].get("source", "")}))
        else:
            groups.setdefault((s["county"], s["trade_group"]), []).append(s)
    for (county_name, group), items in groups.items():
        county = ctx.counties[("IL", county_name)]
        done = []
        for s in sorted(items, key=lambda x: x["shape"] == "rest"):
            geom = evaluate(s["shape"], county, ctx, siblings=done)
            done.append(geom)
            text = idol_regions.get(county_name, {}).get(s["definition_key"])
            if text is None:
                raise KeyError(f"{county_name}: definition {s['definition_key']!r} not in current IDOL text")
            wage_feats.append(_feature(geom, {"county": county_name, "trade_group": group, "region": s["region"],
                                              "method": "drawn", "confidence": "Approximate",
                                              "definition_key": s["definition_key"], "drawn_from": text,
                                              "definition_text": text, "note": s.get("note", "")}))
    return union_feats, wage_feats


def main():
    ctx = Ctx()
    specs = json.loads((ROOT / "tools" / "split_specs.json").read_text(encoding="utf-8"))
    rates = json.loads((DATA / "il_rates.json").read_text(encoding="utf-8"))
    idol_regions = {c: v["regions"] for c, v in rates["counties"].items()}
    union_feats, wage_feats = build_splits(specs, ctx, idol_regions)
    l150 = kml_to_features(sorted((ROOT / "sources" / "local150").glob("D*.kml")))
    gp = ROOT / "sources" / "gpcsa" / "areas.geojson"  # split counties read from the GPCSA maps (tools/gpcsa.py)
    if gp.exists():
        union_feats += json.loads(gp.read_text(encoding="utf-8"))["features"]
    shade = shade_remainders(l150 + union_feats, ctx)
    for name, feats in (("special_areas.geojson", l150 + union_feats), ("wage_regions.geojson", wage_feats),
                        ("shade_remainders.geojson", shade)):
        (DATA / name).write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")), encoding="utf-8")
    print(f"{len(l150) + len(union_feats)} special areas, {len(wage_feats)} wage regions, {len(shade)} shade remainders")


def shade_remainders(special_feats: list, ctx: Ctx) -> list:
    """For map shading: each county minus the union's special areas (per mode), so county
    colors and special-area colors don't overlap. Only counties touched by a special area."""
    out = []
    for union in sorted({f["properties"]["union"] for f in special_feats}):
        for mode in ("building", "highway"):
            areas = unary_union([shape(f["geometry"]).buffer(0) for f in special_feats
                                 if f["properties"]["union"] == union and f["properties"]["mode"] in (mode, "both")])
            if areas.is_empty:
                continue
            for (state, county), g in ctx.counties.items():
                if g.intersection(areas).area < 1e-6:
                    continue
                rem = g.difference(areas)
                geom = mapping(rem.simplify(0.0003, preserve_topology=True)) if not rem.is_empty else {"type": "Polygon", "coordinates": []}
                if geom["type"] == "GeometryCollection":
                    polys = [p for p in rem.geoms if p.geom_type in ("Polygon", "MultiPolygon")]
                    geom = mapping(unary_union(polys)) if polys else {"type": "Polygon", "coordinates": []}
                out.append({"type": "Feature", "properties": {"union": union, "mode": mode, "state": state, "county": county}, "geometry": geom})
    return out


if __name__ == "__main__":
    main()
