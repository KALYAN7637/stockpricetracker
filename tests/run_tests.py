"""Tests for login, role-based access control and price tracking (Streamlit AppTest).

Run from the project folder:  python tests/run_tests.py
Uses a temporary data folder, random throw-away test passwords and a fake yfinance (tests/fakes).
"""
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="stock_tracker_test_"))
os.environ["STOCK_TRACKER_DATA_DIR"] = str(TMP)
sys.path[:0] = [str(Path(__file__).parent / "fakes"), str(ROOT)]

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from tracker import auth, storage  # noqa: E402
from tracker.config import USERS  # noqa: E402
from tracker.permissions import PermissionDenied, can_edit  # noqa: E402

APP = str(ROOT / "app.py")
PW = {u: secrets.token_urlsafe(12) for u in USERS}  # throw-away test passwords
results = []


def check(tag, cond=True, at=None):
    errs = [e.value for e in at.exception] if at is not None else []
    ok = bool(cond) and not errs
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + tag + (f"  -> {errs[0][:200]}" if errs else ""))


def as_user(username, page=None):
    """A session that is already logged in as `username` (login itself is tested separately)."""
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["auth_user"] = {"username": username, **USERS[username]}
    at.run()
    if page:
        at.switch_page(f"app_pages/{page}.py").run()
    return at


def texts(at):
    return " ".join([e.value for e in at.markdown] + [e.value for e in at.info] + [e.value for e in at.success]
                    + [e.value for e in at.warning] + [e.value for e in at.title])


def add_stock(at, sym, added, buy, exchange="NSE (India)"):
    [s for s in at.selectbox if s.label == "Exchange"][0].set_value(exchange)
    [t for t in at.text_input if t.label == "Symbol"][0].set_value(sym)
    [n for n in at.number_input if n.label == "Price when added"][0].set_value(added)
    [n for n in at.number_input if n.label == "Price I want to buy at"][0].set_value(buy)
    next(b for b in at.button if b.label == "Add stock").click().run()
    return at


# ---------------------------------------------------------------- unit: permission matrix
U = {u: {"username": u, **p} for u, p in USERS.items()}
expected = {("kalyan", p): True for p in USERS} | {("mahesh", "mahesh"): True, ("mahesh", "kasi"): False,
                                                     ("mahesh", "kalyan"): False, ("kasi", "kasi"): True,
                                                     ("kasi", "mahesh"): False, ("kasi", "kalyan"): False}
check("permission matrix (9 cases)", all(can_edit(U[u], p) == v for (u, p), v in expected.items()))
check("anonymous cannot edit", not any(can_edit(None, p) for p in USERS))
try:
    storage.save_portfolio("kasi", [], U["mahesh"], "should fail")
    check("storage blocks Mahesh writing Kasi's page", False)
except PermissionDenied:
    check("storage blocks Mahesh writing Kasi's page")
check("kasi.json untouched by the blocked write", not (TMP / "portfolios" / "kasi.json").exists())

# ---------------------------------------------------------------- first run + login
at = AppTest.from_file(APP, default_timeout=60).run()
check("first run shows password setup", "first-time setup" in texts(at), at)
for u, pw in PW.items():
    auth.set_password(u, pw)
check("passwords stored hashed, not plain", all(pw not in (TMP / "credentials.json").read_text() for pw in PW.values()))
try:
    auth.set_password("kasi", "short")
    check("weak password rejected", False)
except ValueError:
    check("weak password rejected")

at = AppTest.from_file(APP, default_timeout=60).run()
check("login page shown when logged out", any(b.label == "Log in" for b in at.button) and "Consolidated" not in texts(at), at)
[t for t in at.text_input if t.label == "Username"][0].set_value("mahesh")
[t for t in at.text_input if t.label == "Password"][0].set_value("wrong-password")
next(b for b in at.button if b.label == "Log in").click().run()
check("wrong password rejected", any("Invalid" in e.value for e in at.error) and "auth_user" not in at.session_state, at)
at = AppTest.from_file(APP, default_timeout=60).run()
[t for t in at.text_input if t.label == "Username"][0].set_value("Mahesh ")
[t for t in at.text_input if t.label == "Password"][0].set_value(PW["mahesh"])
next(b for b in at.button if b.label == "Log in").click().run()
check("correct password logs in", at.session_state["auth_user"]["username"] == "mahesh")

at = AppTest.from_file(APP, default_timeout=60).run()
for _ in range(5):
    [t for t in at.text_input if t.label == "Username"][0].set_value("kasi")
    [t for t in at.text_input if t.label == "Password"][0].set_value("nope-nope")
    next(b for b in at.button if b.label == "Log in").click().run()
check("lockout after 5 failed attempts", any("Locked" in e.value for e in at.error), at)

at = AppTest.from_file(str(ROOT / "app_pages" / "kasi.py"), default_timeout=60).run()
check("page file blocks anonymous access", any("log in" in w.value for w in at.warning) and not at.title, at)

# ---------------------------------------------------------------- Mahesh (user)
at = as_user("mahesh", "mahesh")
check("Mahesh: own page editable", "You can update your page" in texts(at), at)
add_stock(at, "tcs", 3500.0, 3300.0)
check("Mahesh: added TCS to own page", any(w["ticker"] == "TCS.NS" for w in storage.load_portfolio("mahesh")), at)
for other in ("kasi", "kalyan"):
    at = as_user("mahesh", other)
    view_only = "View only" in texts(at) and not any(b.label in ("Add stock", "💾 Save changes") for b in at.button)
    check(f"Mahesh: {other.title()} page is view-only", view_only, at)

# ---------------------------------------------------------------- Kasi (user)
at = as_user("kasi", "kasi")
check("Kasi: own page editable", "You can update your page" in texts(at), at)
add_stock(at, "reliance", 1200.0, 1300.0)
check("Kasi: added RELIANCE", any(w["ticker"] == "RELIANCE.NS" for w in storage.load_portfolio("kasi")), at)
at = as_user("kasi", "kasi")
check("Kasi: live price -> buy-zone alert", any("RELIANCE" in s.value and "buy price" in s.value for s in at.success), at)
for other in ("mahesh", "kalyan"):
    at = as_user("kasi", other)
    view_only = "View only" in texts(at) and not any(b.label in ("Add stock", "💾 Save changes") for b in at.button)
    check(f"Kasi: {other.title()} page is view-only", view_only, at)

# ---------------------------------------------------------------- Kalyan (admin)
for page in ("kalyan", "mahesh", "kasi"):
    at = as_user("kalyan", page)
    check(f"Kalyan: can update {page.title()} page", "You can update" in texts(at) and
          (any(b.label == "Add stock" for b in at.button) or any(b.label == "💾 Save changes" for b in at.button)), at)
at = as_user("kalyan", "kasi")
add_stock(at, "aapl", 220.0, 200.0, "US / other (no suffix)")
kasi = storage.load_portfolio("kasi")
check("Kalyan: added AAPL to Kasi's page", any(w["ticker"] == "AAPL" and w["added_by"] == "kalyan" for w in kasi), at)
log = storage.load_audit()
check("audit log records who changed what", log[0]["user"] == "kalyan" and log[0]["page"] == "kasi")

# ---------------------------------------------------------------- consolidated
at = as_user("mahesh")
m = next(x for x in at.metric if x.label == "Stocks tracked")
check("Consolidated: shows every portfolio (3 stocks)", m.value == "3", at)
check("Consolidated: read-only for everyone", not any(b.label in ("Add stock", "💾 Save changes") for b in at.button))

# ---------------------------------------------------------------- Yahoo blocked -> entered prices
os.environ["FAKE_YF_FAIL"] = "1"
st.cache_data.clear()
at = as_user("mahesh", "mahesh")
check("offline: banner + entered price used", any("Live prices unavailable" in i.value for i in at.info) and
      any(x.label == "Current price" and x.value == "₹3,500.00" for x in at.metric), at)
del os.environ["FAKE_YF_FAIL"]

# ---------------------------------------------------------------- logout
at = as_user("kasi")
next(b for b in at.button if "Log out" in b.label).click().run()
check("logout returns to login", "auth_user" not in at.session_state)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
