"""Portfolio storage (one JSON file per page owner) + audit log. Every write is permission-checked."""
import json
from datetime import datetime

from tracker.config import DATA_DIR, OWNER_PAGES
from tracker.permissions import require_edit

PORTFOLIO_DIR = DATA_DIR / "portfolios"
PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
AUDIT_FILE = DATA_DIR / "audit.log"


def _path(owner):
    if owner not in OWNER_PAGES:
        raise ValueError(f"Unknown page: {owner}")
    return PORTFOLIO_DIR / f"{owner}.json"


def load_portfolio(owner):
    try:
        return json.loads(_path(owner).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def load_all():
    return {owner: load_portfolio(owner) for owner in OWNER_PAGES}


def save_portfolio(owner, items, user, action):
    """Write a portfolio after checking the user may edit it; records who did what in the audit log."""
    require_edit(user, owner)
    _path(owner).write_text(json.dumps(items, indent=2), encoding="utf-8")
    audit(user, owner, action)


def audit(user, owner, action):
    entry = {"time": datetime.now().isoformat(timespec="seconds"), "user": user.get("username") if user else None,
             "page": owner, "action": action}
    with AUDIT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def load_audit(limit=50):
    if not AUDIT_FILE.exists():
        return []
    lines = AUDIT_FILE.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines[-limit:]][::-1]
