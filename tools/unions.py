"""The list of unions the site covers lives in site/data/unions.json (shared with the web page)."""
import json
from pathlib import Path

UNIONS_FILE = Path(__file__).resolve().parent.parent / "site" / "data" / "unions.json"


def load_unions(path: Path | None = None) -> list[dict]:
    return json.loads(Path(path or UNIONS_FILE).read_text(encoding="utf-8"))


def idol_groups(unions: list[dict] | None = None, required_only: bool = False) -> list[str]:
    """IDOL trade titles for the configured unions (e.g. "LABORER")."""
    unions = load_unions() if unions is None else unions
    return [u["idol_trade"] for u in unions if u.get("idol_trade") and (u.get("idol_required") or not required_only)]
