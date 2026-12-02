"""Parse `pdftotext -raw` output of an IDOL county prevailing wage PDF."""
import re

REGIONS = "All|ALL|N|S|E|W|NE|NW|SE|SW"
ROW = re.compile(rf"^(?P<trade>[A-Z][A-Z0-9 ,/&.'()-]*?) (?P<rg>{REGIONS}) (?P<type>[A-Z&]{{2,4}}) (?:(?P<cls>\d+) )?(?P<nums>\d+\.\d+(?: \d+\.\d+)+)\s*$")
NO_TRADE = re.compile(rf"^(?P<rg>{REGIONS}) (?P<type>[A-Z&]{{2,4}}) (?:(?P<cls>\d+) )?(?P<nums>\d+\.\d+(?: \d+\.\d+)+)\s*$")
POSTED =re.compile(r"posted on (\d{1,2})/(\d{1,2})/(\d{4})")
HEADER = re.compile(r"County Prevailing Wage Rates posted on")
DEF_START = re.compile(r"^([A-Z][A-Za-z0-9 ,&/'.]*?(?:\s*\([A-Za-z ]+\))?)\s+[-–—]\s+(.*)$")
DIRECTIONS = {"NORTH", "SOUTH", "EAST", "WEST", "NORTHEAST", "NORTHWEST", "SOUTHEAST", "SOUTHWEST", "CENTRAL"}
from tools.unions import idol_groups

GROUPS = tuple(idol_groups())  # from site/data/unions.json
MULTIPLIERS = {1.0, 1.5, 2.0, 2.5, 3.0}


def trade_group(trade: str, groups=None):
    for g in (GROUPS if groups is None else groups):
        if trade == g or trade.startswith(g + ",") or trade.startswith(g + " "):
            return g
    return None


def _split_nums(nums):
    """Assign numbers to columns. Foreman and Other Ins may be blank."""
    n = [float(x) for x in nums]
    base = n[0]
    if len(n) > 1 and n[1] in MULTIPLIERS and len(n) >= 5 and all(v in MULTIPLIERS for v in n[1:5]):
        foreman, rest = None, n[1:]
    else:
        foreman, rest = n[1], n[2:]
    ot, rest = rest[:4], rest[4:]
    if len(rest) == 7:
        hw, pen, vac, trng, other, a15, a20 = rest
    elif len(rest) == 6:
        hw, pen, vac, trng, a15, a20 = rest
        other = None
    else:
        raise ValueError(f"unexpected column count: {nums}")
    return dict(base=base, foreman=foreman, ot_mf=ot[0], ot_sa=ot[1], ot_su=ot[2], ot_hol=ot[3], hw=hw,
                pension=pen, vac=vac, trng=trng, other_ins=other, add_ot_15=a15, add_ot_20=a20)


def _sections(lines):
    rows_part, expl, classes = [], [], []
    where = rows_part
    for line in lines:
        if line.startswith("Explanations "):
            where = expl
            continue
        if line.startswith("The following list is considered"):
            where = []  # holiday boilerplate, discarded
            continue
        if line.startswith("EXPLANATION OF CLASSES"):
            where = classes
            continue
        if HEADER.search(line):
            continue
        where.append(line)
    return rows_part, expl, classes


def _definitions(lines):
    defs, key = {}, None
    for line in lines:
        m = DEF_START.match(line)
        if m and m.group(1).strip().upper() not in DIRECTIONS and m.group(1)[0].isupper() and m.group(1).split()[0][1:2].isalpha():
            key = m.group(1).strip()
            defs[key] = m.group(2).strip()
        elif key:
            defs[key] += " " + line.strip()
    return defs


def _class_text(lines):
    out, key = {}, None
    for line in lines:
        head = re.split(r" [-–—] ", line)[0]
        if head and not re.search(r"[a-z]", head) and re.match(r"^[A-Z]", head) and len(head) > 3:
            key = head.strip()
            body = line[len(head):].lstrip(" -")
            out[key] = (out.get(key, "") + " " + body).strip()
        elif key:
            out[key] += " " + line.strip()
    return out


def parse_county(text: str) -> dict:
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    m = POSTED.search(text)
    posted = f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m else None
    rows_part, expl, classes = _sections(lines)
    rows, pending = [], []
    for line in rows_part:
        r = ROW.match(line) or NO_TRADE.match(line)
        if not r:
            if re.fullmatch(r"[A-Z][A-Z0-9 ,/&.'()-]*", line.strip()):
                pending.append(line.strip())
            else:
                pending = []
            continue
        trade = r["trade"].strip() if "trade" in r.groupdict() and r["trade"] else " ".join(pending)
        pending = []
        if not trade:
            continue
        rg = "All" if r["rg"] in ("All", "ALL") else r["rg"]
        rows.append({"trade": trade, "region": rg, "type": r["type"], "cls": r["cls"],
                     **_split_nums(r["nums"].split())})
    return {"posted": posted, "rows": rows, "regions": _definitions(expl), "class_text": _class_text(classes)}
