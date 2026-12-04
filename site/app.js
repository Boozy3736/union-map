// Page wiring: load data, map, search, render.
import { parseCsv, decodeText } from "./js/csv.js";
import { locateCounty, resolveUnionRates, resolveUnionAt, nearbyCounties, latestGuard, DEFAULT_UNIONS } from "./js/lookup.js";
import { pickUnions, pickerLabel } from "./js/picker.js";
import { createRatesLoader } from "./js/rates.js";
import { geocodeAddress } from "./js/geocode.js";
import { resolveDbRates, dbNumbers } from "./js/davisbacon.js";
import { renderPlace, renderCards, renderAllTrades, banner, colorFor, esc } from "./js/ui.js";

const UNION_DATA_DATE = "2026-12-02";
const $ = (id) => document.getElementById(id);
const banners = $("banners");

async function getJson(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}
const REQUIRED = {
  "assignments.csv": ["union", "state", "county", "mode", "local", "confidence", "note", "source", "as_of", "contact"],
  "locals.csv": ["union", "local", "name_city", "address", "phone", "website"],
};
async function getCsv(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  const name = path.split("/").pop();
  const { rows, errors, missing } = parseCsv(decodeText(await r.arrayBuffer()), REQUIRED[name] || []);
  if (missing.length) {
    banner(banners, "bad", `<code>${esc(name)}</code> is missing required column(s): ${missing.map(esc).join(", ")}. Results below may be wrong or incomplete until the file is fixed.`);
  }
  if (errors.length) {
    banner(banners, "warn", `Some rows in <code>${esc(path.split("/").pop())}</code> could not be read and were skipped: ` +
      errors.map((e) => `line ${e.line} (${esc(e.reason)})`).join(", "));
  }
  return rows;
}

const data = {};
const ratesLoader = createRatesLoader(getJson);
const PICK_KEY = "union-map:unions";
let selected = [];
const listedKeys = () => data.unions.filter((u) => !u.idol_catch_all).map((u) => u.key);
const selectedUnions = () => data.unions.filter((u) => selected.includes(u.key));

function saveSelection() {
  try { localStorage.setItem(PICK_KEY, JSON.stringify(selected)); } catch { /* storage blocked: fine */ }
  try {
    const url = new URL(location.href);
    const defaults = data.unions.filter((u) => u.default).map((u) => u.key).join(",");
    if (selected.join(",") === defaults) url.searchParams.delete("unions");
    else url.searchParams.set("unions", selected.join(","));
    history.replaceState(null, "", url);
  } catch { /* ignore */ }
}

function buildPicker() {
  let stored = null;
  try { stored = localStorage.getItem(PICK_KEY); } catch { /* ignore */ }
  const defaults = data.unions.filter((u) => u.default).map((u) => u.key);
  selected = pickUnions({ param: new URLSearchParams(location.search).get("unions"), stored, all: data.unions.map((u) => u.key), defaults: defaults.length ? defaults : undefined });
  const box = (u) => `<label title="${esc(u.full_name || u.name)}"><input type="checkbox" value="${esc(u.key)}"${selected.includes(u.key) ? " checked" : ""}> ${esc(u.name)}</label>`;
  const withLocals = data.unions.filter((u) => u.jurisdiction !== false);
  const wagesOnly = data.unions.filter((u) => u.jurisdiction === false && !u.idol_catch_all);
  $("unionpick-list").innerHTML =
    `<div class="unionpick-h">Union locals + IL wages</div>${withLocals.map(box).join("")}` +
    (wagesOnly.length ? `<div class="unionpick-h">IL wages only (other trades)</div><div class="unionpick-cols">${wagesOnly.map(box).join("")}</div>` : "");
  $("shade").innerHTML = `<option value="">None</option>` + data.unions.filter((u) => u.jurisdiction !== false).map((u) => `<option value="${esc(u.key)}">${esc(u.name)}</option>`).join("");
  const sync = () => {
    $("unionpick-label").textContent = pickerLabel(selected.filter((k) => listedKeys().includes(k)), data.unions.filter((u) => !u.idol_catch_all));
    $("unionpick-list").querySelectorAll("input").forEach((i) => { i.checked = selected.includes(i.value); });
    saveSelection();
    if (current) lookup(current.pt, current.label, current.provider);
  };
  $("unionpick-list").addEventListener("change", () => {
    selected = [...$("unionpick-list").querySelectorAll("input:checked")].map((i) => i.value);
    sync();
  });
  document.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => {
    selected = b.dataset.pick === "all" ? data.unions.map((u) => u.key)
      : b.dataset.pick === "default" ? data.unions.filter((u) => u.default).map((u) => u.key) : [];
    sync();
  }));
  document.addEventListener("click", (e) => { if (!$("unionpick").contains(e.target)) $("unionpick").open = false; });
  $("unionpick-label").textContent = pickerLabel(selected.filter((k) => listedKeys().includes(k)), data.unions.filter((u) => !u.idol_catch_all));
}
const guard = latestGuard();
let map, marker, outline, shadeLayer, legend;
let current = null; // {pt, label, provider}

function mode() { return document.querySelector('input[name="mode"]:checked').value; }

// Wage source: the visitor's choice, else Illinois prevailing for IL addresses and Davis-Bacon for Iowa.
let wageChoice = null;
const wageFor = (place) => wageChoice || (place.state === "IA" ? "db" : "il");
function showWage(src) { document.querySelectorAll('input[name="wage"]').forEach((r) => { r.checked = r.value === src; }); }

const wdCache = new Map();
async function loadWds(nums) {
  const out = {};
  await Promise.all(nums.map(async (n) => {
    if (!wdCache.has(n)) {
      try { wdCache.set(n, await getJson(`data/db/${encodeURIComponent(n)}.json`)); } catch { out[n] = { error: "unavailable" }; return; }
    }
    out[n] = wdCache.get(n);
  }));
  return out;
}
const countyNames = (state) => data.counties.features.filter((f) => f.properties.state === state).map((f) => f.properties.county);

async function lookup(pt, label, provider) {
  if (!data.counties) return; // data still loading (or failed; a banner says so)
  const token = guard.start();
  current = { pt, label, provider };
  const place = locateCounty(pt, data.counties);
  if (marker) marker.remove();
  marker = L.marker([pt[1], pt[0]]).addTo(map);
  if (outline) { outline.remove(); outline = null; }
  if (!place) {
    renderPlace($("place"), { outside: true, label });
    $("cards").innerHTML = "";
    $("alltrades").innerHTML = "";
    return;
  }
  const cf = data.counties.features.find((f) => f.properties.state === place.state && f.properties.county === place.county);
  outline = L.geoJSON(cf, { style: { color: "#1f5fae", weight: 2, fill: false }, interactive: false }).addTo(map);
  renderPlace($("place"), { place, label, provider });
  const m = mode();
  const nearby = nearbyCounties(pt, data.counties, place);
  const shown = selectedUnions();
  const unions = Object.fromEntries(shown.filter((u) => u.jurisdiction !== false).map((u) => [u.key, resolveUnionAt(pt, place, nearby, u.key, m, data)]));
  let rates = null, cr = null;
  const src = wageFor(place);
  showWage(src);
  if (src === "db") {
    $("cards").innerHTML = `<p class="hint">Loading Davis-Bacon rates…</p>`;
    const nums = data.dbIndex ? dbNumbers(place, m, data.dbIndex) || [] : [];
    const docs = await loadWds(nums);
    if (!guard.isCurrent(token)) return;
    const names = countyNames(place.state);
    const results = data.dbIndex
      ? Object.fromEntries(shown.map((u) => [u.key, resolveDbRates(place, u, m, data.dbIndex, docs, names)]))
      : Object.fromEntries(shown.map((u) => [u.key, { status: "unavailable", sections: [] }]));
    renderCards($("cards"), unions, null, null, place.state, m, [], shown, { results });
    renderAllTrades($("alltrades"), null, m, data.dbIndex ? resolveDbRates(place, {}, m, data.dbIndex, docs, names, true) : null, place.county);
    return;
  }
  if (place.state === "IL") {
    $("cards").innerHTML = `<p class="hint">Loading rates…</p>`;
    cr = await ratesLoader.load(place.county, data.ratesIndex);
    if (!guard.isCurrent(token)) return; // a newer lookup started while this one waited
    if (cr && !cr.error) rates = Object.fromEntries(shown.map((u) => [u.key, resolveUnionRates(pt, place, u, m, cr, data)]));
  }
  const nearIL = nearby.filter((c) => c.state === "IL");
  renderCards($("cards"), unions, rates, cr, place.state, m, nearIL, shown);
  renderAllTrades($("alltrades"), cr && !cr.error ? cr : null, m);
}

async function search(q) {
  $("place").innerHTML = `<p class="hint">Looking up “${esc(q)}”…</p>`;
  const hit = await geocodeAddress(q);
  if (hit?.error) {
    $("place").innerHTML = `<h2>Address search is unavailable right now</h2><p>Try again in a moment, or click the job site on the map.</p>`;
    $("cards").innerHTML = ""; $("alltrades").innerHTML = "";
    return;
  }
  if (!hit) {
    $("place").innerHTML = `<h2>Address not found</h2><p>Try a nearby intersection or city, or click the map.</p>`;
    $("cards").innerHTML = ""; $("alltrades").innerHTML = "";
    return;
  }
  map.setView([hit.lat, hit.lon], Math.max(map.getZoom(), 10));
  await lookup([hit.lon, hit.lat], hit.label, hit.provider);
}

// ---------- territory shading ----------
let remainders = null;
async function shade(unionKey) {
  if (shadeLayer) { shadeLayer.remove(); shadeLayer = null; }
  if (legend) { legend.remove(); legend = null; }
  if (!unionKey) return;
  const m = mode();
  if (!remainders) {
    try { remainders = await getJson("data/shade_remainders.geojson"); } catch { remainders = { features: [] }; }
  }
  const remain = new Map(remainders.features.filter((f) => f.properties.union === unionKey && f.properties.mode === m)
    .map((f) => [`${f.properties.state}|${f.properties.county}`, f.geometry]));
  const countyShapes = {
    type: "FeatureCollection",
    features: data.counties.features.map((f) => {
      const g = remain.get(`${f.properties.state}|${f.properties.county}`);
      return g ? { ...f, geometry: g } : f;
    }),
  };
  const label = (f) => {
    const { state, county } = f.properties;
    let rows = data.assignments.filter((r) => r.union === unionKey && r.state === state && r.county === county && (r.mode === m || r.mode === "both"));
    if (rows.some((r) => r.mode === m)) rows = rows.filter((r) => r.mode === m);
    const locals = [...new Set(rows.map((r) => r.local))];
    if (!locals.length) return null;
    if (locals.length > 1) return "Split/overlap";
    return locals[0];
  };
  const areas = data.specialAreas.features.filter((f) => f.properties.union === unionKey && (f.properties.mode === m || f.properties.mode === "both"));
  const countyLabels = new Map(countyShapes.features.filter((f) => f.geometry.coordinates.length).map((f) => [f, label(f)]));
  const colors = colorFor([...countyLabels.values(), ...areas.map((f) => f.properties.local)].filter(Boolean));
  const style = (lab) => ({ color: "#ffffff", weight: 0.6, fillColor: colors.get(lab) || "#cccccc", fillOpacity: lab ? 0.45 : 0 });
  shadeLayer = L.layerGroup([
    L.geoJSON({ type: "FeatureCollection", features: [...countyLabels.keys()] }, { style: (f) => style(countyLabels.get(f)), interactive: false }),
    L.geoJSON({ type: "FeatureCollection", features: areas }, { style: (f) => ({ ...style(f.properties.local), weight: 1.2, color: "#333" }), interactive: false }),
  ]).addTo(map);
  if (outline) outline.bringToFront?.();
  const used = [...new Set([...countyLabels.values(), ...areas.map((f) => f.properties.local)].filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  legend = L.control({ position: "topright" });
  legend.onAdd = () => {
    const d = L.DomUtil.create("div", "legend");
    d.innerHTML = used.map((l) => `<div><span class="sw" style="background:${colors.get(l)}"></span>${esc(l)}</div>`).join("");
    L.DomEvent.disableScrollPropagation(d);
    return d;
  };
  legend.addTo(map);
}

// ---------- init ----------
async function init() {
  map = L.map("map", { zoomControl: true }).setView([41.51, -90.53], 9);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  map.on("click", (e) => lookup([e.latlng.lng, e.latlng.lat], `Map point ${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`, ""));

  try {
    const [counties, specialAreas, wageRegions, assignments, locals] = await Promise.all([
      getJson("data/counties.geojson"), getJson("data/special_areas.geojson"), getJson("data/wage_regions.geojson"),
      getCsv("data/assignments.csv"), getCsv("data/locals.csv"),
    ]);
    Object.assign(data, { counties, specialAreas, wageRegions, assignments, locals });
  } catch (e) {
    banner(banners, "bad", `The map data could not be loaded (${esc(e.message)}). Please try again later.`);
    return;
  }
  try { data.unions = await getJson("data/unions.json"); } catch { data.unions = DEFAULT_UNIONS; }
  buildPicker();
  try { data.dbIndex = await getJson("data/db/index.json"); } catch { data.dbIndex = null; }
  try { data.ratesIndex = await getJson("data/il_rates.json"); } catch { data.ratesIndex = null; }
  try { data.ratesStatus = await getJson("data/rates_status.json"); } catch { data.ratesStatus = null; }

  const posted = data.ratesIndex?.posted;
  const st = data.ratesStatus;
  if (st && st.latest_index_folder && st.published_folder && st.latest_index_folder !== st.published_folder) {
    banner(banners, "warn", `IDOL posted newer prevailing wage rates (${esc(st.latest_index_folder)}) that are not loaded here yet — see the county PDF on the ${'<a href="https://labor.illinois.gov/laws-rules/conmed/current-prevailing-rates.html" target="_blank" rel="noopener">IDOL site</a>'}.`);
  }
  const dbChecked = data.dbIndex?.checked?.slice(0, 10);
  const dates = `Union data as of ${UNION_DATA_DATE}` + (posted ? ` · IL rates posted ${posted} (checked for updates daily)` : "")
    + (dbChecked ? ` · Davis-Bacon checked ${dbChecked}` : "");
  $("foot").innerHTML = `${esc(dates)} · <a href="https://labor.illinois.gov/laws-rules/conmed/current-prevailing-rates.html" target="_blank" rel="noopener">IDOL prevailing rates</a> · <a href="https://sam.gov/wage-determinations" target="_blank" rel="noopener">SAM.gov wage determinations</a>`;
  $("disc-dates").textContent = dates + ".";

  $("search").addEventListener("submit", (e) => { e.preventDefault(); search($("q").value.trim()); });
  document.querySelectorAll('input[name="mode"]').forEach((r) => r.addEventListener("change", () => {
    if (current) lookup(current.pt, current.label, current.provider);
    shade($("shade").value);
  }));
  $("shade").addEventListener("change", (e) => shade(e.target.value));
  document.querySelectorAll('input[name="wage"]').forEach((r) => r.addEventListener("change", () => {
    wageChoice = r.value;
    if (current) lookup(current.pt, current.label, current.provider);
  }));
  $("disc-toggle").addEventListener("click", (e) => {
    const full = $("disc-full");
    full.hidden = !full.hidden;
    e.target.setAttribute("aria-expanded", String(!full.hidden));
  });
  const q = new URLSearchParams(location.search).get("q");
  if (q) { $("q").value = q; search(q); }
}

init();
