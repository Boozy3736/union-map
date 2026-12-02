"""Convert IUOE Local 150 district KML files to GeoJSON features."""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"k": "http://www.opengis.net/kml/2.2"}
SOURCE = "https://www.asiplocal150.org/Content/LocationDistrict.aspx"


def _ring(el):
    pts = []
    for tok in el.text.split():
        lon, lat, *_ = tok.split(",")
        pts.append([round(float(lon), 5), round(float(lat), 5)])
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    return pts


def kml_to_features(paths: list[Path]) -> list[dict]:
    feats = []
    for path in paths:
        district = re.search(r"D(\d+)", Path(path).stem).group(1)
        root = ET.parse(path).getroot()
        polys = []
        for poly in root.iter("{%s}Polygon" % NS["k"]):
            outer = poly.find("k:outerBoundaryIs/k:LinearRing/k:coordinates", NS)
            inners = poly.findall("k:innerBoundaryIs/k:LinearRing/k:coordinates", NS)
            polys.append([_ring(outer)] + [_ring(i) for i in inners])
        feats.append({
            "type": "Feature",
            "properties": {"union": "IUOE", "mode": "both", "local": f"Local 150 – District {district}",
                           "confidence": "Confirmed", "note": "", "source": SOURCE},
            "geometry": {"type": "MultiPolygon", "coordinates": polys},
        })
    feats.sort(key=lambda f: int(re.search(r"\d+$", f["properties"]["local"]).group()))
    return feats
