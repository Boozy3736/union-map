// Davis-Bacon (federal) wage determinations for a county, from data/db/ (written daily by tools/sam/update.py).

export const DB_TYPES = { building: ["Building"], highway: ["Highway", "Heavy"] };

export function dbMatches(title, union) {
  return (union.db_match || []).some((p) => new RegExp(p, "i").test(title));
}

// A title like "CARPENTER (HENRY AND ROCK ISLAND COUNTIES)" applies only to the counties it names.
export function appliesToCounty(title, county, countyNames) {
  const up = title.toUpperCase();
  if (!up.includes("COUNT")) return true;
  const named = countyNames.filter((n) => new RegExp(`\\b${n.toUpperCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(up));
  return !named.length || named.includes(county);
}

// Determination numbers for a county and mode, most specific types first, no repeats.
export function dbNumbers(place, mode, dbIndex) {
  const byType = dbIndex?.counties?.[`${place.state}|${place.county}`];
  if (!byType) return null;
  const nums = [];
  for (const t of DB_TYPES[mode]) for (const n of byType[t] || []) if (!nums.includes(n)) nums.push(n);
  return nums;
}

// Determinations limited to particular work: landscaping, river/flood-plain work, dredging, treatment plants.
export const isSpecialWd = (scope) => /\blimited to\b|\bonly\b|^\s*landscaping|dredging|marine construction/i.test(scope || "");
const special = (s) => (isSpecialWd(s.scope) ? 1 : 0);

// {status: ok | none | missing | unavailable, sections: [{number, modification, published, scope, url, types, rows}]}
export function resolveDbRates(place, union, mode, dbIndex, wdDocs, countyNames, matchAll = false) {
  const nums = dbNumbers(place, mode, dbIndex);
  if (!nums) return { status: "missing", sections: [] };
  if (nums.some((n) => !wdDocs[n] || wdDocs[n].error)) return { status: "unavailable", sections: [] };
  const sections = nums.map((n) => {
    const d = wdDocs[n];
    const rows = d.rows.filter((r) => (matchAll || dbMatches(r.title, union)) && appliesToCounty(r.title, place.county, countyNames));
    return { number: d.number, modification: d.modification, published: d.published, scope: d.scope, url: d.url,
      types: dbIndex.wds?.[n]?.types || [], rows };
  }).filter((s) => s.rows.length)
    // general determinations first; ones limited to particular work (landscaping, river work) carry a scope note
    .sort((a, b) => special(a) - special(b) || a.types.length - b.types.length);
  return { status: sections.length ? "ok" : "none", sections };
}
