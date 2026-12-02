// Small geometry helpers for GeoJSON Polygon / MultiPolygon in lon/lat.

function polygons(geometry) {
  if (!geometry) return [];
  if (geometry.type === "Polygon") return [geometry.coordinates];
  if (geometry.type === "MultiPolygon") return geometry.coordinates;
  return [];
}

function inRing([x, y], ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function pointInPolygon(pt, geometry) {
  return polygons(geometry).some(([outer, ...holes]) => inRing(pt, outer) && !holes.some((h) => inRing(pt, h)));
}

export function findContaining(pt, fc) {
  return fc.features.filter((f) => bboxHas(f, pt) && pointInPolygon(pt, f.geometry));
}

function bboxHas(f, [x, y]) {
  if (!f._bbox) {
    let b = [Infinity, Infinity, -Infinity, -Infinity];
    for (const poly of polygons(f.geometry)) for (const [px, py] of poly[0]) {
      b = [Math.min(b[0], px), Math.min(b[1], py), Math.max(b[2], px), Math.max(b[3], py)];
    }
    Object.defineProperty(f, "_bbox", { value: b, enumerable: false });
  }
  const b = f._bbox;
  return x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3];
}

const M_PER_DEG = 111320;

// Distance in meters from pt to the nearest edge of geometry (equirectangular, fine at county scale).
export function distanceToBoundaryMeters([lon, lat], geometry) {
  const kx = Math.cos((lat * Math.PI) / 180) * M_PER_DEG, ky = M_PER_DEG;
  let best = Infinity;
  for (const poly of polygons(geometry)) for (const ring of poly) {
    for (let i = 1; i < ring.length; i++) {
      const ax = (ring[i - 1][0] - lon) * kx, ay = (ring[i - 1][1] - lat) * ky;
      const bx = (ring[i][0] - lon) * kx, by = (ring[i][1] - lat) * ky;
      const dx = bx - ax, dy = by - ay;
      const len2 = dx * dx + dy * dy;
      const t = len2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / len2)) : 0;
      const px = ax + t * dx, py = ay + t * dy;
      best = Math.min(best, Math.hypot(px, py));
    }
  }
  return best;
}

export function nearestFeature(pt, fc, maxMeters) {
  let best = null, bestD = Infinity;
  for (const f of fc.features) {
    const d = pointInPolygon(pt, f.geometry) ? 0 : distanceToBoundaryMeters(pt, f.geometry);
    if (d < bestD) { best = f; bestD = d; }
  }
  return bestD <= maxMeters ? best : null;
}
