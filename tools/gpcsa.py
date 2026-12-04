"""Read union jurisdiction from the GPCSA Illinois county maps (https://gpcsa.org/labor/).

Each map is a 1271x2240 PNG of Illinois. Every local's territory is a flat color with the local's
number printed on it, and the area outside Illinois is transparent.

1. Georeference: fit lon/lat -> pixel (a simple scale/offset projection) so the Illinois outline
   from Census county shapes matches the map's opaque area.
2. Sample a grid of points (~0.02 deg) in every Illinois county, read the map color there (ignoring
   black text and lines), and snap it to the map's palette of territory colors.
3. A person names each palette color's local (from the numbers printed on the map) in
   tools/gpcsa_maps.json.
4. Counties wholly one color become county rows. Counties split between colors become drawn areas
   built from the sampled grid cells (approximate, about 1-2 km).
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, box, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
MAPS = ROOT / "sources" / "gpcsa"
DATA = ROOT / "site" / "data"
CELL = 0.02  # degrees


@lru_cache(maxsize=1)
def il_counties():
    fc = json.loads((DATA / "counties.geojson").read_text(encoding="utf-8"))
    return {f["properties"]["county"]: shape(f["geometry"]).buffer(0) for f in fc["features"] if f["properties"]["state"] == "IL"}


def load_map(name: str) -> np.ndarray:
    return np.array(Image.open(MAPS / f"{name}.png").convert("RGBA"))


class Transform:
    """pixel x = ax*lon + bx ; pixel y = ay*lat + by  (with a mild latitude stretch term cy*lat^2)."""

    def __init__(self, ax, bx, ay, by, cy=0.0):
        self.ax, self.bx, self.ay, self.by, self.cy = ax, bx, ay, by, cy

    def px(self, lon, lat):
        return self.ax * lon + self.bx, self.ay * lat + self.by + self.cy * (lat - 39.7) ** 2

    def to_dict(self):
        return dict(ax=self.ax, bx=self.bx, ay=self.ay, by=self.by, cy=self.cy)


def _rasterize(tf: Transform, size):
    img = Image.new("L", size, 0)
    d = ImageDraw.Draw(img)
    for g in il_counties().values():
        for poly in getattr(g, "geoms", [g]):
            d.polygon([tf.px(x, y) for x, y in poly.exterior.coords], fill=1)
    return np.array(img, dtype=bool)


def iou(tf: Transform, mask: np.ndarray) -> float:
    r = _rasterize(tf, (mask.shape[1], mask.shape[0]))
    return (r & mask).sum() / (r | mask).sum()


def fit_transform(mask: np.ndarray) -> tuple[Transform, float]:
    """Start from the bounding boxes, then refine by coordinate search on IoU."""
    ys, xs = np.nonzero(mask)
    lon0, lat0, lon1, lat1 = unary_union(list(il_counties().values())).bounds
    ax = (xs.max() - xs.min()) / (lon1 - lon0)
    ay = -(ys.max() - ys.min()) / (lat1 - lat0)
    params = [ax, xs.min() - ax * lon0, ay, ys.min() - ay * lat1, 0.0]
    steps = [abs(ax) * 0.01, 4.0, abs(ay) * 0.01, 4.0, 0.5]
    best = iou(Transform(*params), mask)
    for _ in range(6):
        improved = False
        for i in range(len(params)):
            for sgn in (1, -1):
                trial = list(params)
                trial[i] += sgn * steps[i]
                if i == 0:  # keep the map's horizontal center fixed while scaling
                    cx = (xs.min() + xs.max()) / 2
                    lonc = (cx - params[1]) / params[0]
                    trial[1] = cx - trial[0] * lonc
                if i == 2:
                    cyp = (ys.min() + ys.max()) / 2
                    latc = (cyp - params[3]) / params[2]
                    trial[3] = cyp - trial[2] * latc
                s = iou(Transform(*trial), mask)
                if s > best:
                    best, params, improved = s, trial, True
        if not improved:
            steps = [s / 2 for s in steps]
    return Transform(*params), best


def palette_color(rgb, palette, tol=40):
    """Nearest palette color within tolerance, else None."""
    best, bd = None, tol * tol * 3
    for key, c in palette.items():
        d = sum((int(a) - int(b)) ** 2 for a, b in zip(rgb, c))
        if d < bd:
            best, bd = key, d
    return best


def is_ink(rgb):
    """Black/dark text, county lines and their grey anti-aliasing (low saturation, not near-white)."""
    mx, mn = max(rgb), min(rgb)
    return mx < 90 or (mx - mn < 14 and mx < 200)


def sample_counties(img: np.ndarray, tf: Transform, cell=CELL):
    """For each IL county: list of (lon, lat, rgb) at grid points inside it, skipping ink."""
    h, w = img.shape[:2]
    out = {}
    for name, g in il_counties().items():
        x0, y0, x1, y1 = g.bounds
        pts = []
        lon = x0 + cell / 2
        while lon < x1:
            lat = y0 + cell / 2
            while lat < y1:
                if g.contains(Point(lon, lat)):
                    px, py = tf.px(lon, lat)
                    xi, yi = int(round(px)), int(round(py))
                    if 0 <= xi < w and 0 <= yi < h:
                        r, gg, b, a = img[yi, xi]
                        if a > 200 and not is_ink((r, gg, b)):
                            pts.append((lon, lat, (int(r), int(gg), int(b))))
                lat += cell
            lon += cell
        out[name] = pts
    return out


def palette_from(samples, min_points=25, merge=9):
    """Main territory colors on a map: frequent colors, merging near-duplicates (anti-aliasing)."""
    from collections import Counter
    cnt = Counter()
    for pts in samples.values():
        for _, _, rgb in pts:
            cnt[tuple(c // 3 * 3 for c in rgb)] += 1
    pal = []
    for c, n in cnt.most_common():
        if n < min_points:
            break
        if all(sum((a - b) ** 2 for a, b in zip(c, p)) > merge * merge for p, _ in pal):
            pal.append((c, n))
    return {f"c{i}": c for i, (c, _) in enumerate(pal)}


@lru_cache(maxsize=1)
def adjacency():
    cs = il_counties()
    names = list(cs)
    adj = {n: set() for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if cs[a].buffer(0.005).intersects(cs[b]):
                adj[a].add(b)
                adj[b].add(a)
    return adj


def county_shares(samples, palette, tol=12, min_share=0.08):
    """{county: {color_key: share}} for colors covering at least min_share of the county."""
    out = {}
    for county, pts in samples.items():
        tally = {}
        for _, _, rgb in pts:
            k = palette_color(rgb, palette, tol)
            if k:
                tally[k] = tally.get(k, 0) + 1
        total = sum(tally.values()) or 1
        out[county] = {k: v / total for k, v in tally.items() if v / total >= min_share}
    return out


def components(shares):
    """Connected territories: (color, set of counties) where same-color counties touch."""
    adj = adjacency()
    seen, comps = set(), []
    for county, cs in shares.items():
        for color in cs:
            if (county, color) in seen:
                continue
            stack, group = [(county, color)], set()
            while stack:
                c, col = stack.pop()
                if (c, col) in seen:
                    continue
                seen.add((c, col))
                group.add(c)
                for n in adj[c]:
                    if col in shares.get(n, {}) and (n, col) not in seen:
                        stack.append((n, col))
            comps.append((color, group))
    return comps


def classify_pixels(img: np.ndarray, palette: dict, tol=12):
    """Class image: palette index per pixel, -1 ink/unknown, -2 outside Illinois."""
    keys = list(palette)
    cols = np.array([palette[k] for k in keys], dtype=np.int32)
    rgb = img[..., :3].astype(np.int32)
    d = ((rgb[:, :, None, :] - cols[None, None, :, :]) ** 2).sum(-1)
    idx = d.argmin(-1)
    ok = d.min(-1) <= tol * tol * 3
    cls = np.where(ok, idx, -1)
    cls[img[..., 3] < 128] = -2
    return cls, keys


def fill_ink(cls: np.ndarray, rounds=8):
    """Spread neighboring classes into ink pixels so thin county lines and text don't split areas."""
    c = cls.copy()
    for _ in range(rounds):
        hole = c == -1
        if not hole.any():
            break
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            src = np.roll(np.roll(c, dy, 0), dx, 1)
            take = hole & (src >= 0)
            c[take] = src[take]
            hole = c == -1
    return c


def label_components(cls: np.ndarray, min_pixels=400):
    """Connected areas of one class (4-connectivity). Returns label image (-1 = none) and {label: class}."""
    h, w = cls.shape
    lab = -np.ones((h, w), dtype=np.int32)
    owner, nxt = {}, 0
    from collections import deque
    for y0 in range(h):
        row = cls[y0]
        for x0 in np.nonzero((row >= 0) & (lab[y0] < 0))[0]:
            if lab[y0, x0] >= 0:
                continue
            k = row[x0]
            q = deque([(y0, x0)])
            lab[y0, x0] = nxt
            members = [(y0, x0)]
            while q:
                y, x = q.popleft()
                for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= yy < h and 0 <= xx < w and lab[yy, xx] < 0 and cls[yy, xx] == k:
                        lab[yy, xx] = nxt
                        q.append((yy, xx))
                        members.append((yy, xx))
            if len(members) < min_pixels:
                for y, x in members:
                    lab[y, x] = -1
            else:
                owner[nxt] = int(k)
            nxt += 1
    return lab, owner


def read_map(name: str, tf: Transform, step=2):
    """Downsampled component labels for a map, plus a function (lon, lat) -> component id or None."""
    img = load_map(name)[::step, ::step]
    samples = sample_counties(load_map(name), tf)
    palette = palette_from(samples)
    cls, keys = classify_pixels(img, palette)
    cls = fill_ink(cls)
    lab, owner = label_components(cls, min_pixels=400 // (step * step))

    def at(lon, lat):
        px, py = tf.px(lon, lat)
        xi, yi = int(round(px / step)), int(round(py / step))
        if 0 <= yi < lab.shape[0] and 0 <= xi < lab.shape[1]:
            v = lab[yi, xi]
            return int(v) if v >= 0 else None
        return None
    at.lab, at.step = lab, step
    return at, owner, palette, keys


def component_counties(at, cell=CELL):
    """{component: {county: share}} from a grid of points over every IL county."""
    out = {}
    for name, g in il_counties().items():
        x0, y0, x1, y1 = g.bounds
        tally, total = {}, 0
        lon = x0 + cell / 2
        while lon < x1:
            lat = y0 + cell / 2
            while lat < y1:
                if g.contains(Point(lon, lat)):
                    total += 1
                    c = at(lon, lat)
                    if c is not None:
                        tally[c] = tally.get(c, 0) + 1
                lat += cell
            lon += cell
        for c, n in tally.items():
            out.setdefault(c, {})[name] = n / max(total, 1)
    return out


def _transform():
    return Transform(**json.loads((MAPS / "transform.json").read_text(encoding="utf-8")))


def _anchor_component(anchor, cc, at):
    """Component for an anchor: the area covering most of a named county, or the area at/near a pixel."""
    if isinstance(anchor, str):
        best = max(((c, cs.get(anchor, 0)) for c, cs in cc.items()), key=lambda x: x[1], default=(None, 0))
        return best[0] if best[1] > 0 else None
    x, y = anchor[0] // at.step, anchor[1] // at.step
    lab = at.lab
    for r in range(0, 40):
        ys, xs = slice(max(y - r, 0), y + r + 1), slice(max(x - r, 0), x + r + 1)
        vals = lab[ys, xs]
        hit = vals[vals >= 0]
        if hit.size:
            return int(np.bincount(hit).argmax())
    return None


SPLIT_MIN = 0.07   # a local covering at least this share of a county counts as present
WHOLE_MIN = 0.90   # one local covering this much (of the labeled part) gets a plain county row


def _cells(county_geom, at, labels, cell=CELL / 2):
    """Grid cells inside a county, grouped by local label."""
    x0, y0, x1, y1 = county_geom.bounds
    out = {}
    lon = x0
    while lon < x1:
        lat = y0
        while lat < y1:
            c = at(lon + cell / 2, lat + cell / 2)
            lab = labels.get(c)
            if lab:
                out.setdefault(lab, []).append(box(lon, lat, lon + cell, lat + cell))
            lat += cell
        lon += cell
    return out


def build(spec_path=None):
    """Read every GPCSA map in tools/gpcsa_maps.json. Returns rows, split areas, comparisons and problems."""
    spec = json.loads(Path(spec_path or ROOT / "tools" / "gpcsa_maps.json").read_text(encoding="utf-8"))
    src = spec["source"]
    tf = _transform()
    counties = il_counties()
    rows, areas, problems, compare = [], [], {}, {}
    for name, m in list(spec["maps"].items()) + [(k, {"compare": v}) for k, v in spec.get("compare_only", {}).items()]:
        if "compare" in m:
            continue
        at, owner, palette, keys = read_map(name, tf)
        cc = component_counties(at)
        labels, probs = {}, []
        for local, anchors in m["locals"].items():
            for a in anchors:
                comp = _anchor_component(a, cc, at)
                if comp is None:
                    probs.append(f"{local}: anchor {a} found no area")
                elif comp in labels and labels[comp] != local:
                    probs.append(f"{local}: anchor {a} lands in {labels[comp]}'s area")
                else:
                    labels[comp] = local
        problems[name] = probs
        note = "Read from the GPCSA jurisdiction map (Greater Peoria Contractors & Suppliers Assn.); undated."
        if m.get("note"):
            note += " " + m["note"]
        url = f"https://gpcsa.org/wp-content/uploads/{name}.png"
        for county, g in counties.items():
            shares = {}
            for c, cs in cc.items():
                if county in cs and c in labels:
                    lab = m.get("overrides", {}).get(county, {}).get(labels[c], labels[c])
                    shares[lab] = shares.get(lab, 0) + cs[county]
            total = sum(shares.values())
            present = {k: v for k, v in shares.items() if v >= SPLIT_MIN}
            if not present:
                continue
            top, topv = max(present.items(), key=lambda kv: kv[1])
            if len(present) == 1 or topv >= WHOLE_MIN * total:
                extra = "" if total >= 0.85 else " Part of this county is unlabeled on the map."
                for t in m["targets"]:
                    rows.append(dict(union=t, state="IL", county=county, mode="both", local=top, confidence="Likely",
                                     note=(note + extra).strip(), source=url, as_of="2026-12", contact=""))
                continue
            ov = m.get("overrides", {}).get(county, {})
            cells = _cells(g, at, {c: ov.get(l, l) for c, l in labels.items()})
            shapes = {k: unary_union(v).intersection(g) for k, v in cells.items() if k in present}
            covered = unary_union(list(shapes.values()))
            rest = g.difference(covered)
            if not rest.is_empty:  # hand leftover slivers (lines, text, unlabeled bits) to the nearest area
                for piece in getattr(rest, "geoms", [rest]):
                    nearest = min(shapes, key=lambda k: shapes[k].distance(piece))
                    shapes[nearest] = shapes[nearest].union(piece)
            for local, geom in shapes.items():
                geom = geom.buffer(0).simplify(0.002, preserve_topology=True)
                for t in m["targets"]:
                    areas.append({"type": "Feature", "properties": {
                        "union": t, "mode": "both", "local": local, "confidence": "Likely", "county": county,
                        "note": note + " County split between locals; line approximate.", "source": url},
                        "geometry": json.loads(json.dumps(geom.__geo_interface__))})
    return {"rows": rows, "areas": areas, "anchor_problems": problems, "compare": compare}


def write(result=None):
    """Replace the GPCSA-derived rows in site/data, add their locals, and save split areas for tools/splits.py."""
    import csv
    import io
    res = result or build()
    targets = sorted({r["union"] for r in res["rows"]} | {f["properties"]["union"] for f in res["areas"]})
    a_path, l_path = DATA / "assignments.csv", DATA / "locals.csv"
    rows = list(csv.DictReader(io.StringIO(a_path.read_text(encoding="utf-8-sig"))))
    fields = list(rows[0].keys())
    keep = [r for r in rows if r["union"] not in targets]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(keep + res["rows"])
    a_path.write_text(buf.getvalue(), encoding="utf-8", newline="")

    lrows = list(csv.reader(io.StringIO(l_path.read_text(encoding="utf-8-sig"))))
    have = {(r[0], r[1]) for r in lrows[1:]}
    needed = sorted({(r["union"], r["local"]) for r in res["rows"]} | {(f["properties"]["union"], f["properties"]["local"]) for f in res["areas"]})
    for u, loc in needed:
        if (u, loc) not in have:
            lrows.append([u, loc, "", "", "", ""])
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(lrows)
    l_path.write_text(buf.getvalue(), encoding="utf-8", newline="")

    (MAPS / "areas.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": res["areas"]}, separators=(",", ":")), encoding="utf-8")
    uj = json.loads((DATA / "unions.json").read_text(encoding="utf-8"))
    for u in uj:
        if u["key"] in targets:
            u.pop("jurisdiction", None)
            u["jurisdiction_source"] = "GPCSA jurisdiction maps (Illinois only), https://gpcsa.org/labor/"
    (DATA / "unions.json").write_text(json.dumps(uj, indent=1, ensure_ascii=False), encoding="utf-8")
    return targets


if __name__ == "__main__":
    t = write()
    print("updated", len(t), "unions:", ", ".join(t))
