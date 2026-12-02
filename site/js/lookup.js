// Union and wage-rate resolution for a point. Pure functions over loaded data.
import { findContaining, nearestFeature, distanceToBoundaryMeters } from "./geo.js";

export const UNIONS = [
  { key: "IUOE", name: "Operating Engineers", group: "OPERATING ENGINEER" },
  { key: "LIUNA", name: "Laborers", group: "LABORER" },
  { key: "UBC", name: "Carpenters", group: "CARPENTER" },
  { key: "OPCMIA", name: "Cement Masons", group: "CEMENT MASON" },
];
const GROUPS = ["LABORER", "CARPENTER", "CEMENT MASON", "OPERATING ENGINEER"];
const DEF_KEYWORD = { LABORER: "LABOR", CARPENTER: "CARPENT", "CEMENT MASON": "CEMENT", "OPERATING ENGINEER": "OPERATING" };
export const SPLIT_DISTANCE_M = 1609; // 1 mile
const COUNTY_SNAP_M = 500;

export function tradeGroup(trade) {
  for (const g of GROUPS) if (trade === g || trade.startsWith(g + ",") || trade.startsWith(g + " ")) return g;
  return null;
}

export function locateCounty(pt, counties) {
  const hits = findContaining(pt, counties);
  const f = hits[0] || nearestFeature(pt, counties, COUNTY_SNAP_M);
  return f ? { state: f.properties.state, county: f.properties.county } : null;
}

const modeOk = (m, mode) => m === mode || m === "both";

function preferSpecific(cands, mode) {
  return cands.some((c) => c.mode === mode) ? cands.filter((c) => c.mode === mode) : cands;
}

export function resolveUnion(pt, place, union, mode, data) {
  const polys = data.specialAreas.features
    .filter((f) => f.properties.union === union && modeOk(f.properties.mode, mode))
    .filter((f) => findContaining(pt, { features: [f] }).length)
    .map((f) => f.properties);
  let cands = polys.length
    ? polys
    : data.assignments.filter((r) => r.union === union && r.state === place.state && r.county === place.county && modeOk(r.mode, mode));
  cands = preferSpecific(cands, mode);
  const seen = new Set();
  const matches = [];
  for (const c of cands) {
    if (seen.has(c.local)) continue;
    seen.add(c.local);
    matches.push({
      local: c.local, confidence: c.confidence, note: c.note || "", source: c.source || "",
      info: data.locals.find((l) => l.union === union && l.local === c.local) || null,
      contactInfo: c.contact ? data.locals.find((l) => l.local === c.contact) || { local: c.contact } : null,
    });
  }
  const unknown = !matches.length || matches.every((m) => m.confidence === "Unknown");
  return { status: unknown ? "unknown" : matches.length > 1 ? "split" : "single", matches };
}

const TYPES = { building: ["BLD", "ALL"], highway: ["HWY", "ALL"] };

export function resolveRates(pt, place, group, mode, countyRates, data) {
  const rows = (countyRates?.rows || []).filter((r) => tradeGroup(r.trade) === group && TYPES[mode].includes(r.type));
  if (!rows.length) return { status: "none", regions: [] };
  const regionCodes = [...new Set(rows.map((r) => r.region))];
  const defs = Object.entries(countyRates.regions || {}).filter(([k]) => k.toUpperCase().includes(DEF_KEYWORD[group]));
  const defText = defs.map(([k, v]) => `${k} — ${v}`).join("\n\n");
  const entry = (region, extra = {}) => ({ region, rows: rows.filter((r) => r.region === region), definition: defText, confidence: "Approximate", ...extra });

  if (regionCodes.length === 1 && regionCodes[0] === "All") {
    return { status: "single", regions: [{ region: "All", rows, definition: "", confidence: "Confirmed" }] };
  }
  const feats = data.wageRegions.features.filter((f) => f.properties.county === place.county && f.properties.trade_group === group);
  const all = () => regionCodes.filter((r) => r !== "All").sort().map((r) => entry(r));
  if (!feats.length) return { status: "split", regions: all(), reason: "not-drawn" };

  const stale = feats.some((f) => (countyRates.regions || {})[f.properties.definition_key] !== f.properties.drawn_from);
  if (stale) return { status: "split", regions: all(), stale: true, reason: "definition-changed" };

  const inside = feats.find((f) => findContaining(pt, { features: [f] }).length);
  if (!inside) return { status: "split", regions: all(), reason: "outside-drawn" };
  const others = feats.filter((f) => f !== inside);
  const nearLine = others.some((f) => distanceToBoundaryMeters(pt, f.geometry) < SPLIT_DISTANCE_M);
  if (nearLine) return { status: "split", regions: all(), reason: "near-boundary" };
  return { status: "single", regions: [entry(inside.properties.region)] };
}
