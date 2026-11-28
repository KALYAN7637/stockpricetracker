"""Users, roles and paths. Edit USERS to add people (each user owns one page)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("STOCK_TRACKER_DATA_DIR", ROOT / "data"))  # override for tests
DATA_DIR.mkdir(parents=True, exist_ok=True)

ADMIN, USER = "admin", "user"

# username -> profile. The username is also the id of the page that user owns.
USERS = {
    "kalyan": {"name": "Kalyan", "role": ADMIN, "icon": "🧑‍💼"},
    "mahesh": {"name": "Mahesh", "role": USER, "icon": "🧑‍💼"},
    "kasi": {"name": "Kasi", "role": USER, "icon": "🧑‍💻"},
}
OWNER_PAGES = list(USERS)  # one portfolio page per user

MIN_PASSWORD_LEN = 8
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60
