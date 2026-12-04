// Minimal in-browser test runner for the js/ modules. Open tests.html via a local server.
import { pointInPolygon, findContaining, nearestFeature, distanceToBoundaryMeters } from "./geo.js";
import { parseCsv, decodeText } from "./csv.js";
import { locateCounty, resolveUnion, resolveRates, tradeGroup, latestGuard, nearbyCounties, resolveUnionAt, DEFAULT_UNIONS, unionTrades, resolveUnionRates } from "./lookup.js";
import { geocodeAddress } from "./geocode.js";
import { createRatesLoader } from "./rates.js";
import { pickUnions, pickerLabel } from "./picker.js";
import { resolveDbRates, appliesToCounty, dbMatches, isSpecialWd } from "./davisbacon.js";

const results = [];
async function test(name, fn) {
  try { await fn(); results.push([name, true, ""]); }
  catch (e) { results.push([name, false, e.message]); }
}
function eq(a, b, msg = "") {
  const sa = JSON.stringify(a), sb = JSON.stringify(b);
  if (sa !== sb) throw new Error(`${msg} expected ${sb}, got ${sa}`);
}
function ok(v, msg = "assertion failed") { if (!v) throw new Error(msg); }

const sq = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]];
const squareWithHole = { type: "Polygon", coordinates: [sq(0, 0, 10, 10), sq(4, 4, 6, 6)] };
const feat = (props, geometry) => ({ type: "Feature", properties: props, geometry });
const fc = (features) => ({ type: "FeatureCollection", features });

// ---------- geo ----------
await test("pointInPolygon respects holes", () => {
  ok(pointInPolygon([1, 1], squareWithHole), "inside");
  ok(!pointInPolygon([5, 5], squareWithHole), "in hole");
  ok(!pointInPolygon([11, 5], squareWithHole), "outside");
  ok(pointInPolygon([5, 5], { type: "MultiPolygon", coordinates: [[sq(20, 20, 21, 21)], [sq(4.5, 4.5, 5.5, 5.5)]] }), "multipolygon");
});

await test("distanceToBoundaryMeters ~ 1 km for 0.009 deg lat", () => {
  const g = { type: "Polygon", coordinates: [sq(-90, 41, -89, 42)] };
  const d = distanceToBoundaryMeters([-89.5, 41.009], g);
  ok(Math.abs(d - 1000) < 30, `got ${d}`);
});

await test("nearestFeature within max distance", () => {
  const c = fc([feat({ n: "a" }, { type: "Polygon", coordinates: [sq(-90, 41, -89.5, 42)] })]);
  eq(nearestFeature([-89.497, 41.5], c, 500)?.properties.n, "a");
  eq(nearestFeature([-89.4, 41.5], c, 500), null);
});

// ---------- csv ----------
await test("parseCsv handles BOM, CRLF, quotes, blank and short rows", () => {
  const text = "﻿a,b,c\r\n1,\"x, y\",3\r\n\r\n4,5\r\n7,\"say \"\"hi\"\"\",9\r\n,,\r\n";
  const { rows, errors } = parseCsv(text);
  eq(rows, [{ a: "1", b: "x, y", c: "3" }, { a: "7", b: 'say "hi"', c: "9" }]);
  eq(errors, [{ line: 4, reason: "expected 3 columns, found 2" }]);
});

await test("decodeText falls back to Windows-1252", () => {
  const bytes = new Uint8Array([0x63, 0x61, 0x66, 0xe9]); // "café" in cp1252
  eq(decodeText(bytes.buffer), "café");
});

// ---------- lookup fixtures ----------
const counties = fc([
  feat({ state: "IL", county: "West" }, { type: "Polygon", coordinates: [sq(-91, 41, -90, 42)] }),
  feat({ state: "IL", county: "East" }, { type: "Polygon", coordinates: [sq(-90, 41, -89, 42)] }),
]);
const data = {
  counties,
  specialAreas: fc([
    feat({ union: "IUOE", mode: "both", local: "Local 150 – District 8", confidence: "Confirmed", note: "", source: "s" }, { type: "Polygon", coordinates: [sq(-91, 41, -90.5, 42)] }),
    feat({ union: "IUOE", mode: "highway", local: "Local 150 – District 8", confidence: "Likely", note: "hwy", source: "s" }, { type: "Polygon", coordinates: [sq(-91, 41, -90.8, 42)] }),
  ]),
  assignments: [
    { union: "IUOE", state: "IL", county: "West", mode: "both", local: "Local 649", confidence: "Confirmed", note: "", source: "", contact: "" },
    { union: "LIUNA", state: "IL", county: "West", mode: "both", local: "Local 309", confidence: "Confirmed", note: "", source: "", contact: "" },
    { union: "LIUNA", state: "IL", county: "East", mode: "both", local: "Local 44", confidence: "Confirmed", note: "split", source: "", contact: "SWIL" },
    { union: "LIUNA", state: "IL", county: "East", mode: "both", local: "Local 218", confidence: "Confirmed", note: "split", source: "", contact: "SWIL" },
    { union: "UBC", state: "IL", county: "East", mode: "both", local: "Unknown", confidence: "Unknown", note: "call", source: "", contact: "MACRC" },
    { union: "OPCMIA", state: "IL", county: "East", mode: "building", local: "Local 18 / Area 12", confidence: "Confirmed", note: "", source: "", contact: "" },
    { union: "OPCMIA", state: "IL", county: "East", mode: "highway", local: "Local 18 / Area 206", confidence: "Confirmed", note: "", source: "", contact: "" },
  ],
  locals: [
    { union: "CONTACT", local: "MACRC", name_city: "Chicago", phone: "312", address: "", website: "" },
    { union: "CONTACT", local: "SWIL", name_city: "Metro East", phone: "", address: "", website: "" },
    { union: "LIUNA", local: "Local 309", name_city: "Rock Island, IL", phone: "", address: "", website: "" },
  ],
};

await test("locateCounty direct hit, river fallback, and outside", () => {
  eq(locateCounty([-90.5, 41.5], counties), { state: "IL", county: "West" });
  eq(locateCounty([-91.003, 41.5], counties)?.county, "West"); // ~250 m outside
  eq(locateCounty([-86.15, 39.77], counties), null); // Indianapolis
});

await test("resolveUnion: polygon beats county rows", () => {
  const r = resolveUnion([-90.6, 41.5], { state: "IL", county: "West" }, "IUOE", "building", data);
  eq([r.status, r.matches.map((m) => m.local)], ["single", ["Local 150 – District 8"]]);
});

await test("resolveUnion: specific-mode polygon beats 'both'", () => {
  const r = resolveUnion([-90.9, 41.5], { state: "IL", county: "West" }, "IUOE", "highway", data);
  eq([r.status, r.matches[0].confidence, r.matches[0].note], ["single", "Likely", "hwy"]);
});

await test("resolveUnion: no polygon -> county row with local info", () => {
  const r = resolveUnion([-90.2, 41.5], { state: "IL", county: "West" }, "IUOE", "building", data);
  eq(r.matches[0].local, "Local 649");
  const l = resolveUnion([-90.2, 41.5], { state: "IL", county: "West" }, "LIUNA", "building", data);
  eq(l.matches[0].info?.name_city, "Rock Island, IL");
});

await test("resolveUnion: two rows -> split", () => {
  const r = resolveUnion([-89.5, 41.5], { state: "IL", county: "East" }, "LIUNA", "building", data);
  eq([r.status, r.matches.map((m) => m.local)], ["split", ["Local 44", "Local 218"]]);
  eq(r.matches[0].contactInfo?.name_city, "Metro East");
});

await test("resolveUnion: Unknown -> unknown with contact", () => {
  const r = resolveUnion([-89.5, 41.5], { state: "IL", county: "East" }, "UBC", "building", data);
  eq([r.status, r.matches[0].contactInfo?.phone], ["unknown", "312"]);
});

await test("resolveUnion: mode-specific county rows", () => {
  const b = resolveUnion([-89.5, 41.5], { state: "IL", county: "East" }, "OPCMIA", "building", data);
  const h = resolveUnion([-89.5, 41.5], { state: "IL", county: "East" }, "OPCMIA", "highway", data);
  eq([b.matches[0].local, h.matches[0].local], ["Local 18 / Area 12", "Local 18 / Area 206"]);
});

await test("resolveUnion: no rows at all -> unknown", () => {
  const r = resolveUnion([-89.5, 41.5], { state: "IL", county: "East" }, "IUOE", "building", data);
  eq([r.status, r.matches.length], ["unknown", 0]);
});

// ---------- rates ----------
const row = (trade, region, type, base, cls = null) => ({ trade, region, type, cls, base });
const henryRates = {
  rows: [row("OPERATING ENGINEER", "E", "BLD", 49.26, "1"), row("OPERATING ENGINEER", "W", "BLD", 43.0, "1"),
         row("OPERATING ENGINEER", "W", "HWY", 43.0, "1"), row("LABORER", "All", "BLD", 37.65), row("LABORER", "All", "HWY", 37.91),
         row("CARPENTER", "All", "ALL", 40.0)],
  regions: { "OPERATING ENGINEERS (EAST)": "east of 82" },
};
const wageRegions = fc([
  feat({ county: "East", trade_group: "OPERATING ENGINEER", region: "E", definition_key: "OPERATING ENGINEERS (EAST)", drawn_from: "east of 82", confidence: "Approximate" }, { type: "Polygon", coordinates: [sq(-89.5, 41, -89, 42)] }),
  feat({ county: "East", trade_group: "OPERATING ENGINEER", region: "W", definition_key: "OPERATING ENGINEERS (EAST)", drawn_from: "east of 82", confidence: "Approximate" }, { type: "Polygon", coordinates: [sq(-90, 41, -89.5, 42)] }),
]);
const rdata = { ...data, wageRegions };
const east = { state: "IL", county: "East" };

await test("resolveRates: inside region far from internal line -> single", () => {
  const r = resolveRates([-89.2, 41.5], east, "OPERATING ENGINEER", "building", henryRates, rdata);
  eq([r.status, r.regions.map((x) => x.region), r.regions[0].rows[0].base], ["single", ["E"], 49.26]);
});

await test("resolveRates: within 1 mile of internal line -> split both regions", () => {
  const r = resolveRates([-89.494, 41.5], east, "OPERATING ENGINEER", "building", henryRates, rdata);
  eq([r.status, r.regions.map((x) => x.region).sort()], ["split", ["E", "W"]]);
  eq(r.regions[0].definition, "OPERATING ENGINEERS (EAST) — east of 82");
});

await test("resolveRates: county edge does not count as a boundary", () => {
  const r = resolveRates([-89.002, 41.5], east, "OPERATING ENGINEER", "building", henryRates, rdata);
  eq(r.status, "single");
});

await test("resolveRates: changed definition text -> split (needs review)", () => {
  const changed = { ...henryRates, regions: { "OPERATING ENGINEERS (EAST)": "east of 78" } };
  const r = resolveRates([-89.2, 41.5], east, "OPERATING ENGINEER", "building", changed, rdata);
  eq([r.status, r.stale], ["split", true]);
});

await test("resolveRates: no regions -> single All; mode filter", () => {
  const b = resolveRates([-89.2, 41.5], east, "LABORER", "building", henryRates, rdata);
  const h = resolveRates([-89.2, 41.5], east, "LABORER", "highway", henryRates, rdata);
  eq([b.status, b.regions[0].region, b.regions[0].rows[0].base, h.regions[0].rows[0].base], ["single", "All", 37.65, 37.91]);
  const c = resolveRates([-89.2, 41.5], east, "CARPENTER", "highway", henryRates, rdata);
  eq(c.regions[0].rows.length, 1); // ALL rows count for both modes
});

await test("resolveRates: split county without drawn regions -> all regions", () => {
  const r = resolveRates([-89.2, 41.5], east, "OPERATING ENGINEER", "building", henryRates, { ...data, wageRegions: fc([]) });
  eq([r.status, r.regions.map((x) => x.region)], ["split", ["E", "W"]]);
});

await test("resolveRates: trade not listed -> none", () => {
  const r = resolveRates([-89.2, 41.5], east, "CEMENT MASON", "building", henryRates, rdata);
  eq(r.status, "none");
});

await test("tradeGroup", () => {
  eq([tradeGroup("LABORER, SKILLED"), tradeGroup("CEMENT MASON"), tradeGroup("ELECTRICIAN")], ["LABORER", "CEMENT MASON", null]);
});

// ---------- geocode ----------
await test("geocodeAddress uses OpenStreetMap only (Census blocks browsers via CORS)", async () => {
  const calls = [];
  const fakeFetch = async (url) => {
    calls.push(url);
    return { ok: true, json: async () => [{ lat: "41.5", lon: "-90.5", display_name: "Moline" }] };
  };
  const r = await geocodeAddress("619 16th St Moline IL", fakeFetch);
  eq([r.lat, r.lon, r.provider], [41.5, -90.5, "OpenStreetMap"]);
  eq([calls.length, calls[0].startsWith("https://nominatim.openstreetmap.org/")], [1, true]);
});

await test("geocodeAddress reports service failure separately from 'not found'", async () => {
  eq(await geocodeAddress("x", async () => { throw new TypeError("Failed to fetch"); }), { error: "unavailable" });
  eq(await geocodeAddress("x", async () => ({ ok: false, status: 429, json: async () => ({}) })), { error: "unavailable" });
});

await test("geocodeAddress returns null when nothing matches", async () => {
  eq(await geocodeAddress("nowhere", async () => ({ ok: true, json: async () => [] })), null);
});

// ---------- review fixes ----------
await test("latestGuard: only the newest lookup may render (stale-lookup race)", () => {
  const g = latestGuard();
  const first = g.start(), second = g.start();
  eq([g.isCurrent(first), g.isCurrent(second)], [false, true]);
});

await test("nearbyCounties lists other counties within 300 m, not the county itself", () => {
  const near = nearbyCounties([-90.001, 41.5], counties, { state: "IL", county: "West" }, 300);
  eq(near, [{ state: "IL", county: "East" }]);
  eq(nearbyCounties([-90.5, 41.5], counties, { state: "IL", county: "West" }, 300), []);
});

await test("resolveUnionAt: near a county line with a different local -> split, labeled by county", () => {
  const r = resolveUnionAt([-90.001, 41.5], { state: "IL", county: "West" }, [{ state: "IL", county: "East" }], "LIUNA", "building", data);
  eq([r.status, r.matches.map((m) => m.local)], ["split", ["Local 309", "Local 44", "Local 218"]]);
  ok(r.matches[1].note.includes("East County"), r.matches[1].note);
});

await test("resolveUnionAt: near a county line with the same answer -> unchanged", () => {
  const r = resolveUnionAt([-90.001, 41.5], { state: "IL", county: "West" }, [], "LIUNA", "building", data);
  eq([r.status, r.matches.map((m) => m.local)], ["single", ["Local 309"]]);
});

const starkRates = {
  rows: [row("LABORER", "E", "BLD", 40), row("LABORER", "W", "BLD", 35), row("LABORER, SKILLED", "All", "BLD", 41),
         row("LABORER", "All", "HWY", 42), row("LABORER", "All", "O&C", 30), row("OPERATING ENGINEER", "All", "FLT", 50, "1")],
  regions: { "OPERATING ENGINEERS (EAST)": "east of 82" },
};
await test("resolveRates: whole-county rows stay in every region entry (Stark LABORER, SKILLED)", () => {
  const wr = fc([
    feat({ county: "East", trade_group: "LABORER", region: "E", definition_key: "K", drawn_from: "t" }, { type: "Polygon", coordinates: [sq(-89.5, 41, -89, 42)] }),
    feat({ county: "East", trade_group: "LABORER", region: "W", definition_key: "K", drawn_from: "t" }, { type: "Polygon", coordinates: [sq(-90, 41, -89.5, 42)] }),
  ]);
  const r = resolveRates([-89.2, 41.5], east, "LABORER", "building", { ...starkRates, regions: { K: "t" } }, { ...data, wageRegions: wr });
  eq([r.status, r.regions[0].region, r.regions[0].rows.map((x) => x.trade)], ["single", "E", ["LABORER", "LABORER, SKILLED"]]);
  const s = resolveRates([-89.2, 41.5], east, "LABORER", "building", starkRates, { ...data, wageRegions: fc([]) });
  ok(s.regions.every((g) => g.rows.some((x) => x.trade === "LABORER, SKILLED")), "skilled row in every region");
});

await test("resolveRates: highway mode includes oil & chip, floating and river rows; building does not", () => {
  const h = resolveRates([-89.2, 41.5], east, "LABORER", "highway", starkRates, rdata);
  eq(h.regions[0].rows.map((x) => x.type), ["HWY", "O&C"]);
  const oe = resolveRates([-89.2, 41.5], east, "OPERATING ENGINEER", "highway", starkRates, rdata);
  eq(oe.regions[0].rows.map((x) => x.type), ["FLT"]);
  const b = resolveRates([-89.2, 41.5], east, "OPERATING ENGINEER", "building", starkRates, rdata);
  eq(b.status, "none");
});

await test("rates loader: failure is reported as unavailable and not cached; not-listed is null", async () => {
  let calls = 0, fail = true;
  const loader = createRatesLoader(async () => { calls++; if (fail) throw new Error("HTTP 503"); return { rows: [] }; });
  const index = { counties: { Knox: {} } };
  eq(await loader.load("Knox", index), { error: "unavailable" });
  fail = false;
  eq(await loader.load("Knox", index), { rows: [] });
  await loader.load("Knox", index);
  eq(calls, 2);
  eq(await loader.load("Nowhere", index), null);
  eq(await loader.load("Knox", null), { error: "unavailable" });
});

await test("parseCsv reports missing required columns", () => {
  const { rows, missing } = parseCsv("union,state,county\nLIUNA,IL,Knox\n", ["union", "state", "county", "confidence"]);
  eq([rows.length, missing], [1, ["confidence"]]);
  eq(parseCsv("a,b\n1,2\n", ["a"]).missing, []);
});

// ---------- configurable unions + picker ----------
await test("tradeGroup and resolveRates follow the configured union list", () => {
  const unions = [{ key: "IBEW", name: "Electricians", idol_trade: "ELECTRICIAN", idol_definition_keyword: "ELECTRIC" }];
  eq([tradeGroup("ELECTRICIAN", ["ELECTRICIAN"]), tradeGroup("ELECTRICIAN")], ["ELECTRICIAN", null]);
  const cr = { rows: [row("ELECTRICIAN", "All", "BLD", 48.8)], regions: { "ELECTRICIANS (EAST)": "east" } };
  const r = resolveRates([-89.2, 41.5], east, "ELECTRICIAN", "building", cr, { ...rdata, unions });
  eq([r.status, r.regions[0].rows[0].base], ["single", 48.8]);
});

await test("pickUnions: URL beats saved choice beats all; unknown keys dropped", () => {
  const all = ["IUOE", "LIUNA", "UBC", "OPCMIA"];
  eq(pickUnions({ param: "UBC,LIUNA,XYZ", stored: '["IUOE"]', all }), ["LIUNA", "UBC"]);
  eq(pickUnions({ param: null, stored: '["IUOE","OPCMIA"]', all }), ["IUOE", "OPCMIA"]);
  eq(pickUnions({ param: null, stored: "not json", all }), all);
  eq(pickUnions({ param: null, stored: null, all }), all);
  eq(pickUnions({ param: "", stored: null, all }), all);
});

await test("pickerLabel summarizes the selection", () => {
  const us = [{ key: "IUOE", name: "Operating Engineers" }, { key: "LIUNA", name: "Laborers" }, { key: "UBC", name: "Carpenters" }];
  eq(pickerLabel(["IUOE", "LIUNA", "UBC"], us), "All (3)");
  eq(pickerLabel(["LIUNA"], us), "Laborers");
  eq(pickerLabel(["IUOE", "UBC"], us), "2 of 3 selected");
  eq(pickerLabel([], us), "None selected");
});

await test("pickUnions: default list when nothing saved, and when a saved choice has no known keys", () => {
  const all = ["IUOE", "LIUNA", "T-ELECTRICIAN"], defaults = ["IUOE", "LIUNA"];
  eq(pickUnions({ param: null, stored: null, all, defaults }), defaults);
  eq(pickUnions({ param: null, stored: '["BAC","IBEW"]', all, defaults }), defaults);
  eq(pickUnions({ param: null, stored: "[]", all, defaults }), []);
});

// ---------- every trade on the IDOL sheets ----------
const multiRates = {
  rows: [row("ELECTRICIAN", "All", "BLD", 48.8), row("ELECTRONIC SYSTEM TECH", "All", "BLD", 31), row("PLUMBER", "All", "BLD", 50),
         row("SIGN HANGER", "All", "BLD", 30), row("FENCE ERECTOR", "All", "BLD", 35), row("LABORER", "All", "BLD", 37)],
  regions: {},
};
const ibew = { key: "IBEW", name: "Electricians", idol_trades: ["ELECTRICIAN", "ELECTRONIC SYSTEM TECH"], jurisdiction: false };
const ua = { key: "UA", name: "Plumbers", idol_trades: ["PLUMBER"], jurisdiction: false };
const other = { key: "OTHER", name: "Other trades", idol_catch_all: true, jurisdiction: false };
const allUnions = [...DEFAULT_UNIONS, ibew, ua, other];

await test("resolveUnionRates: one section per trade in the union", () => {
  const r = resolveUnionRates([-89.2, 41.5], east, ibew, "building", multiRates, { ...rdata, unions: allUnions });
  eq([r.status, r.sections.map((x) => x.trade), r.sections.map((x) => x.regions[0].rows[0].base)],
     ["ok", ["ELECTRICIAN", "ELECTRONIC SYSTEM TECH"], [48.8, 31]]);
});

await test("resolveUnionRates: catch-all union gets every trade no other union claims", () => {
  const r = resolveUnionRates([-89.2, 41.5], east, other, "building", multiRates, { ...rdata, unions: allUnions });
  eq(r.sections.map((x) => x.trade), ["SIGN HANGER", "FENCE ERECTOR"]);
});

await test("resolveUnionRates: one trade's regions don't split another trade (Henry millwrights)", () => {
  const cr = { rows: [row("CARPENTER", "All", "BLD", 35.25), row("MILLWRIGHT", "N", "BLD", 53.28), row("MILLWRIGHT", "S", "BLD", 40.92)], regions: {} };
  const ubc = { key: "UBC", name: "Carpenters", idol_trades: ["CARPENTER", "MILLWRIGHT"] };
  const r = resolveUnionRates([-89.2, 41.5], east, ubc, "building", cr, { ...rdata, unions: [ubc] });
  eq(r.sections.map((x) => [x.trade, x.status]), [["CARPENTER", "single"], ["MILLWRIGHT", "split"]]);
});

await test("resolveUnionRates: nothing listed -> none", () => {
  eq(resolveUnionRates([-89.2, 41.5], east, ua, "highway", multiRates, { ...rdata, unions: allUnions }).status, "none");
});

await test("unionTrades: explicit list, single primary trade, or none", () => {
  eq([unionTrades(ibew), unionTrades({ idol_trade: "LABORER" }), unionTrades({})], [["ELECTRICIAN", "ELECTRONIC SYSTEM TECH"], ["LABORER"], []]);
});

// ---------- Davis-Bacon ----------
const dbIndex = {
  wds: { IL20260001: { types: ["Building"] }, IL20260012: { types: ["Heavy", "Highway"] }, IL20260020: { types: ["Building", "Heavy", "Highway"] } },
  counties: { "IL|Rock Island": { Building: ["IL20260001", "IL20260020"], Heavy: ["IL20260012", "IL20260020"], Highway: ["IL20260012", "IL20260020"] } },
};
const dbRow = (title, rate, fringe = "10.00") => ({ title, rate, fringe, source: "CARP0004-010", effective: "2026-05-01" });
const wdDocs = {
  IL20260001: { number: "IL20260001", modification: 8, published: "2026-12-03", scope: "", url: "u1", rows: [dbRow("CARPENTER", 40), dbRow("ELECTRICIAN", 48.8), dbRow("CEMENT MASON/CONCRETE FINISHER", 33)] },
  IL20260012: { number: "IL20260012", modification: 4, published: "2026-12-03", scope: "Heavy Construction", url: "u2",
    rows: [dbRow("CARPENTER (HENRY AND ROCK ISLAND COUNTIES)", 40), dbRow("CARPENTER (BUREAU COUNTY)", 40.28), dbRow("POWER EQUIPMENT OPERATOR: CRANE", 50)] },
  IL20260020: { number: "IL20260020", modification: 2, published: "2026-07-14", scope: "Landscaping work", url: "u3", rows: [dbRow("LANDSCAPE LABORER", 25)] },
};
const ilNames = ["Rock Island", "Henry", "Bureau", "Mercer"];
const ubcDb = { key: "UBC", name: "Carpenters", db_match: ["^CARPENTER"] };

await test("dbMatches: case-insensitive patterns", () => {
  eq([dbMatches("Carpenter/Lather", ubcDb), dbMatches("MILLWRIGHT", ubcDb), dbMatches("X", { key: "Z" })], [true, false, false]);
});

await test("appliesToCounty: county-named titles only apply to those counties", () => {
  eq([appliesToCounty("CARPENTER (HENRY AND ROCK ISLAND COUNTIES)", "Rock Island", ilNames),
      appliesToCounty("CARPENTER (BUREAU COUNTY)", "Rock Island", ilNames),
      appliesToCounty("CARPENTER", "Rock Island", ilNames)], [true, false, true]);
});

await test("resolveDbRates: building uses Building determinations, highway uses Heavy + Highway", () => {
  const place = { state: "IL", county: "Rock Island" };
  const b = resolveDbRates(place, ubcDb, "building", dbIndex, wdDocs, ilNames);
  eq([b.status, b.sections.map((s) => s.number), b.sections[0].rows.map((r) => r.rate)], ["ok", ["IL20260001"], [40]]);
  const h = resolveDbRates(place, ubcDb, "highway", dbIndex, wdDocs, ilNames);
  eq([h.sections.map((s) => s.number), h.sections[0].rows.map((r) => r.title)], [["IL20260012"], ["CARPENTER (HENRY AND ROCK ISLAND COUNTIES)"]]);
});

await test("resolveDbRates: no matching titles -> none; county not in index -> missing", () => {
  const place = { state: "IL", county: "Rock Island" };
  eq(resolveDbRates(place, { key: "X", db_match: ["^ROOFER"] }, "building", dbIndex, wdDocs, ilNames).status, "none");
  eq(resolveDbRates({ state: "IL", county: "Cook" }, ubcDb, "building", dbIndex, wdDocs, ilNames).status, "missing");
});

await test("resolveDbRates: a determination file that failed to load is reported", () => {
  const place = { state: "IL", county: "Rock Island" };
  const r = resolveDbRates(place, ubcDb, "building", dbIndex, { IL20260001: { error: "unavailable" } }, ilNames);
  eq(r.status, "unavailable");
});

await test("resolveDbRates: general determinations are listed before landscaping-only ones", () => {
  const place = { state: "IL", county: "Rock Island" };
  const docs = { ...wdDocs, IL20260001: { ...wdDocs.IL20260001, rows: [...wdDocs.IL20260001.rows, dbRow("LABORER", 30)] } };
  const idx = { ...dbIndex, counties: { "IL|Rock Island": { Building: ["IL20260020", "IL20260001"] } } };
  const r = resolveDbRates(place, {}, "building", idx, docs, ilNames, true);
  eq(r.sections.map((s) => s.number), ["IL20260001", "IL20260020"]);
  eq([isSpecialWd("Heavy Construction projects limited to work on the Mississippi"), isSpecialWd("Excludes Landscape Projects"),
      isSpecialWd("Heavy Construction (Does not include work on the Mississippi)")], [true, false, false]);
});

// ---------- report ----------
const failed = results.filter((r) => !r[1]).length;
document.getElementById("summary").textContent = `${results.length - failed} passed, ${failed} failed`;
document.getElementById("summary").dataset.failed = failed;
document.getElementById("results").innerHTML = results
  .map(([n, p, m]) => `<li class="${p ? "pass" : "fail"}">${p ? "PASS" : "FAIL"} — ${n}${m ? `: <code>${m}</code>` : ""}</li>`)
  .join("");
