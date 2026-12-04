// Rendering helpers. All text from data files is escaped.

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const money = (n) => (n == null ? "" : n.toFixed(2));
const badge = (c) => `<span class="badge ${esc(c)}">${esc(c)}</span>`;
const link = (url, text) => (url && /^https?:\/\//.test(url) ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : "");
const REGION_NAMES = { N: "North", S: "South", E: "East", W: "West", NE: "Northeast", NW: "Northwest", SE: "Southeast", SW: "Southwest", All: "Whole county" };

function contactLine(info) {
  if (!info) return "";
  const bits = [info.name_city, info.address, info.phone].filter(Boolean).map(esc);
  const web = link(info.website, "website");
  return `<div class="meta">${bits.join(" · ")}${web ? (bits.length ? " · " : "") + web : ""}</div>`;
}

export function renderPlace(el, p) {
  if (p.outside) {
    el.innerHTML = `<h2>Outside Illinois/Iowa coverage</h2><p>${esc(p.label)}</p><p>This tool covers Illinois and Iowa only.</p>`;
    return;
  }
  el.innerHTML = `<h2>${esc(p.place.county)} County, ${esc(p.place.state)}</h2>
    <p>${esc(p.label)}${p.provider ? ` <span class="meta">(located by ${esc(p.provider)})</span>` : ""}</p>`;
}

function unionBlock(res) {
  if (res.status === "unknown" && !res.matches.length) {
    return `<div class="match"><div class="local">No information yet ${badge("Unknown")}</div><p class="note">This union's jurisdiction hasn't been added for this county yet.</p></div>`;
  }
  if (res.status === "unknown") {
    const m = res.matches[0];
    const c = m?.contactInfo;
    const who = c ? `${esc(c.local)}${c.phone ? " " + esc(c.phone) : ""}` : "the union";
    return `<div class="match"><div class="local">Unknown ${badge("Unknown")}</div>
      <p class="note">Unknown — call ${who}.</p>${m?.note ? `<p class="note">${esc(m.note)}</p>` : ""}
      ${c ? contactLine(c) : ""}${m?.source ? `<div class="meta">${link(m.source, "Source")}</div>` : ""}</div>`;
  }
  const flag = res.status === "split"
    ? `<div class="flag">Split/overlap — confirm. More than one local is listed for this spot.</div>` : "";
  const same = (k) => res.matches.every((m) => JSON.stringify(m[k]) === JSON.stringify(res.matches[0][k]));
  if (res.status === "split" && same("contactInfo") && same("source")) {
    // Shared note shown once; a local's extra wording (beyond the shared note) shown beside it.
    const counts = new Map();
    res.matches.forEach((m) => counts.set(m.note, (counts.get(m.note) || 0) + 1));
    const base = [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0];
    const m0 = { ...res.matches[0], note: base };
    const extra = (n) => (n === base ? "" : n.startsWith(base) ? n.slice(base.length).trim() : n);
    return flag + res.matches.map((m) => `<div class="match"><div class="local">${esc(m.local)} ${badge(m.confidence)}</div>${contactLine(m.info)}${extra(m.note) ? `<p class="note">${esc(extra(m.note))}</p>` : ""}</div>`).join("") +
      `${m0.note ? `<p class="note">${esc(m0.note)}</p>` : ""}
       ${m0.contactInfo ? `<div class="meta">Who to call: ${esc(m0.contactInfo.local)}${m0.contactInfo.phone ? " " + esc(m0.contactInfo.phone) : ""}</div>` : ""}
       ${m0.source ? `<div class="meta">${link(m0.source, "Source")}</div>` : ""}`;
  }
  return flag + res.matches.map((m) => `<div class="match">
      <div class="local">${esc(m.local)} ${badge(m.confidence)}</div>
      ${contactLine(m.info)}
      ${m.note ? `<p class="note">${esc(m.note)}</p>` : ""}
      ${m.contactInfo ? `<div class="meta">Who to call: ${esc(m.contactInfo.local)}${m.contactInfo.phone ? " " + esc(m.contactInfo.phone) : ""}</div>` : ""}
      ${m.source ? `<div class="meta">${link(m.source, "Source")}</div>` : ""}
    </div>`).join("");
}

const TYPE_LABEL = { "O&C": "oil & chip", FLT: "floating", RIV: "river work" };
const total = (r) => r.base + r.hw + r.pension + r.vac + r.trng + (r.other_ins || 0);

export function ratesTable(rows, withTrade = false) {
  const addOt = rows.some((r) => r.add_ot_15 || r.add_ot_20);
  const head = `<tr>${withTrade ? "<th>Trade</th><th>Rg</th><th>Type</th>" : ""}<th>${withTrade ? "C" : "Class"}</th><th>Base</th><th>Foreman</th><th>H/W</th><th>Pension</th><th>Vac</th><th>Trng</th><th>Other</th><th>Total pkg</th>${addOt ? '<th title="Additional amount owed per overtime hour at 1.5x / 2.0x">Add OT 1.5x</th><th>Add OT 2.0x</th>' : ""}</tr>`;
  const body = rows.map((r) => `<tr>${withTrade ? `<td>${esc(r.trade)}</td><td>${esc(r.region)}</td><td>${esc(r.type)}</td>` : ""}
    <td>${withTrade ? esc(r.cls ?? "") : esc((r.cls ? "Class " + r.cls : "Journeyman") + (TYPE_LABEL[r.type] ? ` (${TYPE_LABEL[r.type]})` : ""))}</td><td>${money(r.base)}</td><td>${money(r.foreman)}</td>
    <td>${money(r.hw)}</td><td>${money(r.pension)}</td><td>${money(r.vac)}</td><td>${money(r.trng)}</td><td>${money(r.other_ins)}</td><td>${money(total(r))}</td>${addOt ? `<td>${money(r.add_ot_15)}</td><td>${money(r.add_ot_20)}</td>` : ""}</tr>`).join("");
  return `<div class="tablewrap"><table><thead>${head}</thead><tbody>${body}</tbody></table></div>`;
}

function ratesBlock(rr, countyRates, classText) {
  if (!rr || rr.status === "none") return `<div class="rates"><p class="meta">No IDOL rate listed for this trade and type of work.</p></div>`;
  const why = {
    "near-boundary": "This spot is within about a mile of a wage-region line, so every region's rate is shown. Check which applies.",
    "not-drawn": "This county is split into wage regions that aren't drawn on this map. Check which applies using the state's description.",
    "definition-changed": "IDOL changed this county's region description since the map lines were drawn. Every region is shown until the lines are reviewed.",
    "outside-drawn": "This county is split into wage regions. Check which applies.",
  }[rr.reason];
  const regs = rr.regions.map((g) => `${rr.regions.length > 1 || g.region !== "All" ? `<h5>${esc(REGION_NAMES[g.region] || g.region)} region ${g.region !== "All" ? badge(g.confidence) : ""}</h5>` : ""}${ratesTable(g.rows)}`).join("");
  const def = rr.regions[0]?.definition;
  return `<div class="rates">
    ${why ? `<div class="flag">${esc(why)}</div>` : ""}
    ${regs}
    ${def ? `<details><summary>State's region description</summary><p class="deftext">${esc(def)}</p></details>` : ""}
    ${classText ? `<details><summary>Class descriptions</summary><p class="deftext">${esc(classText)}</p></details>` : ""}
  </div>`;
}

const titleCase = (t) => t.toLowerCase().replace(/\b([a-z])/g, (c) => c.toUpperCase()).replace(/\bOe\b/, "OE").replace(/\bPwr\b/, "Power").replace(/\bEqmt\b/, "Equipment").replace(/\bAbt-Gen\b/, "Abatement (General)").replace(/\bAbt-Mec\b/, "Abatement (Mechanical)").replace(/\bIi\b/g, "II");

// All of a union's trades: one block per trade (headed when the union has more than one).
function unionRatesBlock(ur, countyRates, mode) {
  const foot = `<div class="meta">${link(countyRates.pdf, "IDOL county rate schedule (PDF)")} · Total pkg = base + H/W + pension + vacation + training + other.</div>`;
  if (!ur || ur.status === "none") return `<div class="rates"><p class="meta">No IDOL rate listed for these trades and this type of work.</p>${foot}</div>`;
  const many = ur.sections.length > 1;
  return ur.sections.map((sec) => `${many ? `<h4 class="trade-title">${esc(titleCase(sec.trade))}</h4>` : ""}${ratesBlock(sec, countyRates, classTextFor(countyRates, sec.trade.split(/[ ,]/)[0], mode))}`).join("") + foot;
}

function classTextFor(countyRates, group, mode) {
  const want = mode === "highway" ? /HIGHWAY|HEAVY/ : /BUILDING/;
  const entries = Object.entries(countyRates?.class_text || {}).filter(([k]) => group && k.includes(group));
  const pick = entries.filter(([k]) => want.test(k));
  return (pick.length ? pick : entries).map(([k, v]) => `${k} — ${v}`).join("\n\n");
}

const RATES_UNAVAILABLE = `<div class="rates"><div class="flag">The IDOL rates for this county couldn't be loaded. Try again in a moment, or see the <a href="https://labor.illinois.gov/laws-rules/conmed/current-prevailing-rates.html" target="_blank" rel="noopener">IDOL county schedules</a>.</div></div>`;

const longTitle = (t) => (t.length <= 110 ? esc(t)
  : `<details class="longtitle"><summary>${esc(t.slice(0, 100))}…</summary>${esc(t)}</details>`);
const DB_UNAVAILABLE = `<div class="rates"><div class="flag">The Davis-Bacon determinations for this county couldn't be loaded. Try again in a moment, or search <a href="https://sam.gov/wage-determinations" target="_blank" rel="noopener">SAM.gov</a>.</div></div>`;

function dbTable(rows, withWd = false) {
  const tot = (r) => { const f = Number(r.fringe); return r.fringe !== "" && Number.isFinite(f) ? money(r.rate + f) : ""; };
  const body = rows.map((r) => `<tr>${withWd ? `<td>${esc(r.wd)}</td>` : ""}<td class="dbtitle">${longTitle(r.title)}</td><td>${money(r.rate)}</td><td>${esc(r.fringe)}</td><td>${tot(r)}</td><td class="meta">${esc(r.source)} ${esc(r.effective || "")}</td></tr>`).join("");
  return `<div class="tablewrap"><table class="db"><thead><tr>${withWd ? "<th>WD</th>" : ""}<th>Classification</th><th>Rate</th><th>Fringe</th><th>Total</th><th>Union rate / effective</th></tr></thead><tbody>${body}</tbody></table></div>`;
}

function dbBlock(res) {
  if (!res || res.status === "missing") return `<div class="rates"><p class="meta">No Davis-Bacon determination is on file here for this county.</p></div>`;
  if (res.status === "unavailable") return DB_UNAVAILABLE;
  if (res.status === "none") return `<div class="rates"><p class="meta">No matching classification in this county's Davis-Bacon determinations. See the all-classifications table below, or SAM.gov.</p></div>`;
  return res.sections.map((sec) => `<div class="rates"><h5>${link(sec.url, sec.number)} <span class="meta">· Mod ${esc(sec.modification)} · ${esc(sec.published)} · ${esc(sec.types.join(", "))}</span></h5>
    ${sec.scope ? `<p class="meta">${esc(sec.scope)}</p>` : ""}${dbTable(sec.rows)}</div>`).join("");
}

export function renderCards(el, unionResults, rateResults, countyRates, state, mode, nearIL = [], unions = [], db = null) {
  if (!unions.length) {
    el.innerHTML = `<p class="hint">No unions selected. Use the Unions menu at the top to pick one or more.</p>`;
    return;
  }
  const lineNote = nearIL.length
    ? `<div class="flag">This spot is within a few hundred feet of the ${nearIL.map((c) => esc(c.county)).join(" / ")} County line. If the job is across the line, that county's rates apply.</div>` : "";
  // The catch-all "Other trades" card only appears when this county lists unmatched trades.
  const showable = unions.filter((u) => !u.idol_catch_all || (!db && state === "IL" && rateResults?.[u.key]?.status === "ok"));
  el.innerHTML = showable.map((u) => {
    let rates = "";
    if (db) rates = dbBlock(db.results?.[u.key]);
    else if (state === "IL" && !u.idol_trades && !u.idol_trade && !u.idol_catch_all) rates = `<div class="rates"><p class="meta">No Illinois prevailing wage trade is set for this union.</p></div>`;
    else if (state === "IL" && countyRates?.error) rates = RATES_UNAVAILABLE;
    else if (state === "IL" && !countyRates) rates = `<div class="rates"><p class="meta">IDOL has no rate schedule listed for this county.</p></div>`;
    else if (state === "IL") rates = lineNote + unionRatesBlock(rateResults?.[u.key], countyRates, mode);
    else if (state === "IA") rates = `<div class="rates"><p class="meta">Iowa has no state prevailing wage law. Switch the wage rates toggle to Davis-Bacon for federal rates.</p></div>`;
    const work = mode === "highway" ? "Highway / Heavy" : "Building";
    const title = db
      ? `Davis-Bacon (federal) — ${esc(u.name)} <span class="meta">(${work})</span>`
      : state === "IL"
      ? `Illinois Prevailing Wage — ${esc(u.name)} <span class="meta">(${work}${countyRates?.posted ? `, posted ${esc(countyRates.posted)}` : ""})</span>`
      : "Prevailing Wage";
    const ratesSection = rates ? `<section class="pw"><h4 class="pw-title">${title}</h4>${rates}</section>` : "";
    const who = u.jurisdiction === false
      ? `<div class="match"><p class="note unavailable">Local union information isn't available yet for this trade.${u.idol_catch_all ? " These are trades the state lists that aren't matched to a union on this page." : ""}</p></div>`
      : unionBlock(unionResults[u.key]);
    return `<article class="card"><h3 title="${esc(u.full_name || u.name)}">${esc(u.name)}</h3>${who}${ratesSection}</article>`;
  }).join("");
}

export function renderAllTrades(el, countyRates, mode, dbAll = null, county = "") {
  if (dbAll) {
    if (dbAll.status !== "ok") { el.innerHTML = ""; return; }
    const rows = dbAll.sections.flatMap((s) => s.rows.map((r) => ({ ...r, wd: s.number })));
    el.innerHTML = `<details class="card"><summary>All Davis-Bacon classifications in ${esc(county)} County (${mode === "highway" ? "heavy & highway" : "building"})</summary>${dbTable(rows, true)}</details>`;
    return;
  }
  if (!countyRates) { el.innerHTML = ""; return; }
  el.innerHTML = `<details class="card"><summary>All trades in ${esc(countyRates.county)} County (every type: BLD building, HWY highway, ALL both, O&amp;C oil &amp; chip, FLT floating, RIV river)</summary>${ratesTable(countyRates.rows, true)}</details>`;
}

export function banner(container, kind, html) {
  const d = document.createElement("div");
  d.className = `banner ${kind}`;
  d.innerHTML = html;
  container.appendChild(d);
}

const PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac",
  "#1f77b4", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#17becf", "#bcbd22", "#7f7f7f"];
export function colorFor(locals) {
  const sorted = [...new Set(locals)].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  const map = new Map(sorted.map((l, i) => [l, PALETTE[i % PALETTE.length]]));
  map.set("Split/overlap", "#8a8a8a");
  map.set("Unknown", "#f4c2c7");
  return map;
}
