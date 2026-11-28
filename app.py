"""Stock Price Tracker — entry point.

Run:  streamlit run app.py

Not logged in  -> only the login page (or first-run password setup) is reachable.
Logged in      -> Consolidated + Kalyan + Mahesh + Kasi pages. Everyone can view all pages;
                  Kalyan (admin) can update any page, Mahesh and Kasi only their own.
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from tracker import auth  # noqa: E402
from tracker.config import MIN_PASSWORD_LEN, USERS  # noqa: E402
from tracker.permissions import can_edit  # noqa: E402
from tracker.views import sidebar_account  # noqa: E402

st.set_page_config(page_title="Stock Price Tracker", page_icon="💹", layout="wide")


def first_run_setup():
    st.title("💹 Stock Price Tracker — first-time setup")
    st.info("No passwords are set yet. Choose a password for each user (at least "
            f"{MIN_PASSWORD_LEN} characters). This screen disappears once passwords are saved. "
            "You can also set passwords from a terminal with `python manage_users.py`.")
    with st.form("setup"):
        pw = {}
        for u, p in USERS.items():
            c1, c2 = st.columns(2)
            pw[u] = (c1.text_input(f"{p['icon']} {p['name']} password ({p['role']})", type="password", key=f"pw_{u}"),
                     c2.text_input(f"Repeat {p['name']} password", type="password", key=f"pw2_{u}"))
        if st.form_submit_button("Save passwords", type="primary"):
            problems = [f"{USERS[u]['name']}: passwords don't match" for u, (a, b) in pw.items() if a != b]
            problems += [f"{USERS[u]['name']}: {auth.validate_password(a)}" for u, (a, _) in pw.items()
                         if auth.validate_password(a)]
            if problems:
                for p in problems:
                    st.error(p)
            else:
                for u, (a, _) in pw.items():
                    auth.set_password(u, a)
                st.success("Passwords saved — please log in.")
                st.rerun()


def login_page():
    if not auth.configured_users():
        first_run_setup()
        return
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        st.title("💹 Stock Price Tracker")
        st.caption("Log in to see the consolidated view and everyone's portfolios.")
        with st.form("login"):
            username = st.text_input("Username", placeholder="kalyan, mahesh or kasi")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary", width="stretch"):
                ok, msg = auth.login(username, password)
                if ok:
                    st.rerun()
                st.error(msg)


user = auth.current_user()
if not user:
    nav = st.navigation([st.Page(login_page, title="Log in", icon="🔐")])
    
else:
    sidebar_account()
    owner_pages = [
        st.Page(f"app_pages/{u}.py", title=f"{p['name']}{' ✏️' if can_edit(user, u) else ''}", icon=p["icon"],
                url_path=u)
        for u, p in USERS.items()
    ]
    nav = st.navigation({
        "Overview": [st.Page("app_pages/consolidated.py", title="Consolidated", icon="📊", default=True)],
        "Portfolios": owner_pages,
    })
nav.run()
