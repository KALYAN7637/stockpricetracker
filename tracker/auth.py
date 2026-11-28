"""Password authentication.

* Passwords are never stored in plain text: PBKDF2-HMAC-SHA256 with a random 16-byte salt and 310,000 iterations
  (standard library only), saved in data/credentials.json.
* Comparison uses hmac.compare_digest (constant time).
* Login attempts are rate-limited per browser session.
"""
import hashlib
import hmac
import json
import secrets
import time

import streamlit as st

from tracker.config import DATA_DIR, LOCKOUT_SECONDS, MAX_LOGIN_ATTEMPTS, MIN_PASSWORD_LEN, USERS

CRED_FILE = DATA_DIR / "credentials.json"
ITERATIONS = 310_000


# ---------------------------------------------------------------- credential store
def _load():
    try:
        return json.loads(CRED_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _hash(password, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), ITERATIONS).hex()


def validate_password(password):
    if len(password or "") < MIN_PASSWORD_LEN:
        return f"Password must be at least {MIN_PASSWORD_LEN} characters."
    return None


def set_password(username, password):
    """Create or replace a user's password. Raises ValueError for unknown users or weak passwords."""
    if username not in USERS:
        raise ValueError(f"Unknown user: {username}")
    problem = validate_password(password)
    if problem:
        raise ValueError(problem)
    creds = _load()
    salt = secrets.token_hex(16)
    creds[username] = {"salt": salt, "hash": _hash(password, salt), "iterations": ITERATIONS}
    CRED_FILE.write_text(json.dumps(creds, indent=2), encoding="utf-8")


def verify(username, password):
    rec = _load().get((username or "").strip().lower())
    if not rec:
        _hash(password or "", "00" * 16)  # similar timing for unknown users
        return False
    return hmac.compare_digest(rec["hash"], _hash(password or "", rec["salt"]))


def configured_users():
    return [u for u in _load() if u in USERS]


# ---------------------------------------------------------------- session
def current_user():
    """The logged-in user's profile dict (username, name, role, icon) or None."""
    return st.session_state.get("auth_user")


def login(username, password):
    """Returns (ok, message). Applies a lockout after too many failed attempts in this session."""
    locked_until = st.session_state.get("auth_locked_until", 0)
    if time.time() < locked_until:
        return False, f"Too many failed attempts. Try again in {int(locked_until - time.time())} s."
    username = (username or "").strip().lower()
    if verify(username, password):
        st.session_state.auth_user = {"username": username, **USERS[username]}
        st.session_state.auth_failures = 0
        return True, f"Welcome, {USERS[username]['name']}!"
    fails = st.session_state.get("auth_failures", 0) + 1
    st.session_state.auth_failures = fails
    if fails >= MAX_LOGIN_ATTEMPTS:
        st.session_state.auth_locked_until = time.time() + LOCKOUT_SECONDS
        st.session_state.auth_failures = 0
        return False, f"Too many failed attempts. Locked for {LOCKOUT_SECONDS} s."
    return False, "Invalid username or password."


def logout():
    for key in ("auth_user", "auth_failures", "auth_locked_until"):
        st.session_state.pop(key, None)
