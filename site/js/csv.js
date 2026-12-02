// Excel-tolerant CSV parsing: BOM, CRLF, quoted fields, blank rows, Windows-1252 text.

export function decodeText(buffer) {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
  } catch {
    return new TextDecoder("windows-1252").decode(buffer);
  }
}

function records(text) {
  const out = [];
  let row = [], field = "", quoted = false, line = 1, rowLine = 1;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; } else quoted = false;
      } else {
        if (c === "\n") line++;
        field += c;
      }
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); out.push({ row, line: rowLine });
      row = []; field = ""; line++; rowLine = line;
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); out.push({ row, line: rowLine }); }
  return out;
}

export function parseCsv(text, required = []) {
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  const recs = records(text);
  if (!recs.length) return { rows: [], errors: [], missing: [...required] };
  const header = recs[0].row.map((h) => h.trim());
  const missing = required.filter((c) => !header.includes(c));
  const rows = [], errors = [];
  for (const { row, line } of recs.slice(1)) {
    if (row.every((v) => v.trim() === "")) continue;
    if (row.length !== header.length) {
      errors.push({ line, reason: `expected ${header.length} columns, found ${row.length}` });
      continue;
    }
    rows.push(Object.fromEntries(header.map((h, i) => [h, row[i].trim()])));
  }
  return { rows, errors, missing };
}
