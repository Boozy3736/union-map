// Union and wage-rate resolution for a point. Pure functions over loaded data.
import { findContaining, nearestFeature, distanceToBoundaryMeters } from "./geo.js";

// The four original unions; the page loads the real list from data/unions.json (data.unions).
export const DEFAULT_UNIONS = [
  { key: "IUOE", name: "Operating Engineers", idol_trade: "OPERATING ENGINEER", idol_definition_keyword: "OPERATING" },
  { key: "LIUNA", name: "Laborers", idol_trade: "LABORER", idol_definition_keyword: "LABOR" },
  { key: "UBC", name: "Carpenters", idol_trade: "CARPENTER", idol_definition_keyword: "CARPENT" },
  { key: "OPCMIA", name: "Cement Masons", idol_trade: "CEMENT MASON", idol_definition_keyword: "CEMENT" },
];
const groupsOf = (unions) => unions.map((u) => u.idol_trade).filter(Boolean);
export const SPLIT_DISTANCE_M = 1609; // 1 mile
const COUNTY_SNAP_M = 500;

export function tradeGroup(trade, groups = groupsOf(DEFAULT_UNIONS)) {
  for (const g of groups) if (trade === g || trade.startsWith(g + ",") || trade.startsWith(g + " ")) return g;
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

export const TYPES = { building: ["BLD", "ALL"], highway: ["HWY", "ALL", "O&C", "FLT", "RIV"] };

export function resolveRates(pt, place, group, mode, countyRates, data) {
  const unions = data.unions || DEFAULT_UNIONS;
  const groups = groupsOf(unions);
  const keyword = (unions.find((u) => u.idol_trade === group)?.idol_definition_keyword || group).toUpperCase();
  return rateFor(pt, place, (t) => tradeGroup(t, groups) === group, group, keyword, mode, countyRates, data);
}

// The IDOL trade titles a union covers: an explicit list, or its single primary title.
export function unionTrades(u) {
  return u.idol_trades || (u.idol_trade ? [u.idol_trade] : []);
}

// A drawn wage region for trade group "LABORER" also applies to "LABORER, SKILLED" etc.
const featureFits = (tradeGroupName, trade) => trade === tradeGroupName || trade.startsWith(tradeGroupName + ",") || trade.startsWith(tradeGroupName + " ");

// Rates for every trade of a union, each resolved on its own (one trade's regions never split another).
export function resolveUnionRates(pt, place, union, mode, countyRates, data) {
  const unions = data.unions || DEFAULT_UNIONS;
  const listed = [...new Set((countyRates?.rows || []).map((r) => r.trade))];
  let trades;
  if (union.idol_catch_all) {
    const claimed = new Set(unions.filter((u) => !u.idol_catch_all).flatMap(unionTrades));
    trades = listed.filter((t) => !claimed.has(t));
  } else {
    const mine = unionTrades(union);
    trades = mine.filter((t) => listed.includes(t));
  }
  const sections = trades
    .map((t) => ({ trade: t, ...rateFor(pt, place, (x) => x === t, t, t.split(/[ ,/-]/)[0].slice(0, 6).toUpperCase(), mode, countyRates, data) }))
    .filter((s) => s.status !== "none");
  return { status: sections.length ? "ok" : "none", sections };
}

function rateFor(pt, place, tradeMatches, group, keyword, mode, countyRates, data) {
  const rows = (countyRates?.rows || []).filter((r) => tradeMatches(r.trade) && TYPES[mode].includes(r.type));
  if (!rows.length) return { status: "none", regions: [] };
  const regionCodes = [...new Set(rows.map((r) => r.region))];
  const defs = Object.entries(countyRates.regions || {}).filter(([k]) => k.toUpperCase().includes(keyword));
  const defText = defs.map(([k, v]) => `${k} — ${v}`).join("\n\n");
  const entry = (region, extra = {}) => ({ region, rows: rows.filter((r) => r.region === region || r.region === "All"), definition: defText, confidence: "Approximate", ...extra });

  if (regionCodes.length === 1 && regionCodes[0] === "All") {
    return { status: "single", regions: [{ region: "All", rows, definition: "", confidence: "Confirmed" }] };
  }
  const feats = data.wageRegions.features.filter((f) => f.properties.county === place.county && featureFits(f.properties.trade_group, group));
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

// Only the newest lookup may render; older async lookups check isCurrent() after each await.
export function latestGuard() {
  let seq = 0;
  return { start: () => ++seq, isCurrent: (t) => t === seq };
}

// Other counties whose edge is within `meters` of pt (county lines are simplified ~50 m, and
// many follow roads, so a geocoded point near a line may belong to either county).
export function nearbyCounties(pt, counties, place, meters = 300) {
  return counties.features
    .filter((f) => !(f.properties.state === place.state && f.properties.county === place.county))
    .filter((f) => findContaining(pt, { features: [f] }).length || distanceToBoundaryMeters(pt, f.geometry) <= meters)
    .map((f) => ({ state: f.properties.state, county: f.properties.county }));
}

// resolveUnion, plus the answers of nearby counties when they differ (shown as a split).
export function resolveUnionAt(pt, place, nearby, union, mode, data) {
  const main = resolveUnion(pt, place, union, mode, data);
  const have = new Set(main.matches.map((m) => m.local));
  const extra = [];
  for (const other of nearby) {
    const r = resolveUnion(pt, other, union, mode, data);
    for (const m of r.matches) {
      if (have.has(m.local)) continue;
      have.add(m.local);
      extra.push({ ...m, note: `Across the line in ${other.county} County, ${other.state} (this spot is within a few hundred feet of the county line). ${m.note}`.trim() });
    }
  }
  if (!extra.length) return main;
  const matches = [...main.matches, ...extra];
  const unknown = matches.every((m) => m.confidence === "Unknown");
  return { status: unknown ? "unknown" : "split", matches, nearLine: true };
}
