"""Parse the text of a Davis-Bacon general wage determination (SAM.gov)."""
import re

SOURCE = re.compile(r"^\s*([A-Z]{4}\d{4}-\d{3}|SU[A-Z]{2}\d{4}-\d{3}|UAVG-[A-Z]{2}-\d{4}-\d{3}|[A-Z]{2,4}\d{0,4}-\d{3})\s+(\d{2})/(\d{2})/(\d{4})\s*$")
RATE = re.compile(r"^(?P<title>.*?)\.{2,}\s*\$\s*(?P<rate>[\d,]+\.\d{2})\s*(?P<fringe>\S.*?)?\s*$")
HEADER_NUM = re.compile(r"General Decision Number:\s*([A-Z]{2}\d{8})\s+(\d{2})/(\d{2})/(\d{4})")
TYPES = re.compile(r"Construction Types?:\s*(.+)")
NAME_FIX = {"De Kalb": "DeKalb", "Du Page": "DuPage", "La Salle": "LaSalle", "St Clair": "St. Clair", "Saint Clair": "St. Clair",
            "Jo Daviess": "Jo Daviess", "Obrien": "O'Brien", "O Brien": "O'Brien"}


def fix_county(name: str) -> str:
    name = " ".join(name.split())
    return NAME_FIX.get(name, name)


def _types(text):
    parts = re.split(r",\s*|\s+and\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def parse_header(lines):
    head = {"number": None, "published": None, "types": [], "counties": [], "scope": "", "modification": 0}
    text = "\n".join(lines[:200])
    m = HEADER_NUM.search(text)
    if m:
        head["number"] = m.group(1)
        head["published"] = f"{m.group(4)}-{m.group(2)}-{m.group(3)}"
    m = TYPES.search(text)
    if m:
        head["types"] = _types(m.group(1))
    # counties: "Counties: <State> Counties of" + a comma list ending in "... and X", or "County: X County in <State>."
    i = next((k for k, l in enumerate(lines) if l.startswith("Count")), None)
    j = next((k for k, l in enumerate(lines) if l.strip().startswith("Modification Number")), len(lines))
    if i is not None:
        rest = lines[i].split(":", 1)[1] if ":" in lines[i] else ""
        m1 = re.match(r"\s*(.+?) County in \w+\.?\s*$", rest)
        body = [l.strip() for l in lines[i + 1:j] if l.strip()]
        if m1:
            head["counties"], scope = [fix_county(m1.group(1))], body
        else:
            rest = re.sub(r"^\s*\w+ Counties of\s*", "", rest).strip()
            end = next((k for k, l in enumerate(body) if re.search(r"\band\b", l)), None)
            if end is None:
                cl, scope = ([rest] if rest else []) + body[:1], body[1:]
            else:
                if re.search(r"\band$", body[end]):
                    end += 1
                cl, scope = ([rest] if rest else []) + body[:end + 1], body[end + 1:]
            joined = " ".join(" ".join(cl).split())
            head["counties"] = [fix_county(n) for n in re.split(r",\s*|\s+and\s+", joined) if n.strip()]
        head["scope"] = " ".join(scope)
    mods = [int(m.group(1)) for l in lines[j:j + 40] for m in [re.match(r"^\s*(\d+)\s+\d{2}/\d{2}/\d{4}\s*$", l)] if m]
    head["modification"] = max(mods) if mods else 0
    return head


def parse_rows(lines):
    rows, pending, group = [], [], None
    source = effective = None
    for raw in lines:
        line = raw.rstrip()
        s = line.strip()
        m = SOURCE.match(line)
        if m:
            source, effective = m.group(1), f"{m.group(4)}-{m.group(2)}-{m.group(3)}"
            pending, group = [], None
            continue
        if not s or s.startswith("Rates") and "Fringes" in s:
            if not s:
                continue
            pending = []
            continue
        if set(s) <= set("-=") and len(s) > 10:
            pending, group = [], None
            continue
        r = RATE.match(line)
        if r and source:
            part = r.group("title").strip()
            indented = line.startswith((" ", "\t"))
            if pending:
                title = " ".join(pending + [part]) if part else " ".join(pending)
                if pending[0].endswith(":") and len(pending) == 1 and indented:
                    group = pending[0]
            elif group and indented:
                title = f"{group} {part}"
            else:
                title = part
            rate = float(r.group("rate").replace(",", ""))
            pending = []
            if rate <= 0:  # "(UNDEFINED)" placeholder lines at $0.00
                continue
            rows.append({"title": " ".join(title.split()), "rate": rate,
                         "fringe": (r.group("fringe") or "").strip(), "source": source, "effective": effective})
            pending = []
            continue
        if source:
            pending.append(s)
            if len(pending) > 80:  # runaway footnote text; equipment-list titles can run ~40 lines
                pending = pending[-80:]
    return rows


def parse_wd(text: str) -> dict:
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[0].startswith('"'):
        lines[0] = lines[0][1:]
    head = parse_header(lines)
    return {**head, "rows": parse_rows(lines)}


def title_counties(title: str, county_names: list[str]) -> list[str]:
    """Counties named in a classification's parenthetical, e.g. "CARPENTER (HENRY AND ROCK ISLAND COUNTIES)"."""
    up = title.upper()
    if "COUNT" not in up:
        return []
    found = [(up.find(n.upper()), n) for n in county_names if re.search(r"\b" + re.escape(n.upper()) + r"\b", up)]
    return [n for _, n in sorted(found)]
