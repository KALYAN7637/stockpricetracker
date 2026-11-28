"""Page renderers: the Consolidated overview and one portfolio page per owner."""
import altair as alt
import pandas as pd
import streamlit as st
import streamlit as st
import yfinance as yf

from tracker import auth, storage
from tracker.config import USERS
from tracker.permissions import PermissionDenied, can_edit, is_admin
from tracker.prices import (COLUMN_CONFIG, EXCHANGES, STATUSES, fetch_quotes, frame, money, now_str,
                            set_current_price, to_ticker)

STATUS_COLORS = ["#16A34A", "#EAB308", "#DC2626", "#2563EB", "#9CA3AF"]


def require_login():
    """Defence in depth: every page stops here if nobody is logged in."""
    user = auth.current_user()
    if not user:
        st.warning("Please log in.")
        st.stop()
    return user


def _quotes_for(tickers):
    tickers = tuple(sorted(set(tickers)))
    return fetch_quotes(tickers) if tickers else ({}, [], "")


def _price_banner(quotes, failed, fetched):
    if failed and not quotes:
        st.info("📴 Live prices unavailable (Yahoo Finance blocked or offline). Showing the last prices entered "
                "manually — the page owner or the admin can update them.")
    elif failed:
        st.warning("No live price for: " + ", ".join(failed) + " — using the last entered price.")
    elif fetched:
        st.caption(f"🟢 Live prices from Yahoo Finance · fetched {fetched} · refreshed every 60 s")


# ================================================================ consolidated
def render_consolidated():
    user = require_login()
    st.title("📊 Consolidated overview")
    st.caption("All portfolios in one place. This page is read-only — updates happen on each person's page.")
    
    near = st.sidebar.slider("'Near' threshold %", 1, 10, 3)
    portfolios = storage.load_all()
    quotes, failed, fetched = _quotes_for(w["ticker"] for items in portfolios.values() for w in items)
    _price_banner(quotes, failed, fetched)
    df = pd.concat([frame(items, quotes, near, USERS[o]["name"]) for o, items in portfolios.items()],
                   ignore_index=True)

    c = st.columns(4)
    c[0].metric("Stocks tracked", len(df))
    c[1].metric("🟢 In buy zone", int((df["Status"] == "🟢 Buy zone").sum()))
    c[2].metric("🟡 Near buy price", int((df["Status"] == "🟡 Near buy price").sum()))
    c[3].metric("Portfolios", f"{sum(1 for v in portfolios.values() if v)} / {len(portfolios)}")

    if df.empty:
        st.info("No stocks yet. Open your own page to add the first one.")
        return

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("##### Stocks per person by status")
        counts = df.groupby(["Owner", "Status"]).size().reset_index(name="stocks")
        chart = alt.Chart(counts).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("Owner:N", title=None), x=alt.X("stocks:Q", title="stocks", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("Status:N", scale=alt.Scale(domain=STATUSES, range=STATUS_COLORS),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=["Owner", "Status", "stocks"]).properties(height=200)
        st.altair_chart(chart, width="stretch")
    with right:
        st.markdown("##### 🎯 Closest to buy price")
        top = df.dropna(subset=["Gap to buy %"]).sort_values("Gap to buy %").head(5)
        for _, r in top.iterrows():
            st.markdown(f"{r['Status'][:2]} **{r['Stock']}** ({r['Owner']}) · {money(r['Price'], r['_cur'])} "
                        f"vs buy {money(r['Buy at'], r['_cur'])} · {r['Gap to buy %']:+.1f}%")

    st.markdown("##### All stocks")
    owners = st.multiselect("Filter by person", list(df["Owner"].unique()), default=list(df["Owner"].unique()))
    st.dataframe(df[df["Owner"].isin(owners)], hide_index=True, width="stretch", column_config=COLUMN_CONFIG)

    st.markdown("##### 🕒 Recent updates")
    log = storage.load_audit(50 if is_admin(user) else 10)
    if log:
        st.dataframe(pd.DataFrame(log), hide_index=True, width="stretch")
    else:
        st.caption("No updates yet.")


# ================================================================ owner page
def render_owner_page(owner):
    user = require_login()
    prof = USERS[owner]
    editable = can_edit(user, owner)


    st.header('Get Current Price')
    def get_stock_price(symbol):
        try:
            stock = yf.Ticker(symbol)
            data = stock.history(period="1d", interval="1m")

            if data.empty:
                return None

            price = data["Close"].dropna().iloc[-1]
            return round(float(price), 2)

        except Exception as e:
            st.error(f"Error fetching stock price: {e}")
            return None


    # Stock input
    symbol = st.text_input(
        "Enter Stock Symbol",
        value="RELIANCE.NS",
        placeholder="Example: TCS.NS"
    )

    if st.button("Get Current Price"):
        symbol = symbol.upper().strip()

        with st.spinner("Fetching stock price..."):
            price = get_stock_price(symbol)

        if price is not None:
            st.metric(
                label=f"{symbol} Latest Available Price",
                value=f"₹ {price:,.2f}"
            )
        else:
            st.error("Stock price unavailable. Check the symbol or try again.")




    st.title(f"{prof['icon']} {prof['name']}'s stocks")
    if editable:
        who = "your page" if user["username"] == owner else f"{prof['name']}'s page as admin"
        st.success(f"✏️ You can update {who}.")
    else:
        st.info(f"👁️ View only — only {prof['name']} and the admin can update this page.")

    items = storage.load_portfolio(owner)

    def save(new_items, action):
        try:
            storage.save_portfolio(owner, new_items, auth.current_user(), action)
        except PermissionDenied as e:  # should never happen via the UI, but enforced anyway
            st.error(f"⛔ {e}")
            st.stop()

    # ---- add (editors only)
    if editable:
        with st.expander("➕ Add a stock", expanded=not items):
            with st.form(f"add_{owner}", clear_on_submit=True):
                c1, c2, c3 = st.columns([1.3, 1.5, 1.5])
                exch = c1.selectbox("Exchange", list(EXCHANGES))
                sym = c2.text_input("Symbol", placeholder="e.g. RELIANCE, TCS, AAPL")
                name = c3.text_input("Display name (optional)")
                p1, p2, p3 = st.columns(3)
                added = p1.number_input("Price when added", min_value=0.0, step=1.0, format="%.2f")
                buy = p2.number_input("Price I want to buy at", min_value=0.0, step=1.0, format="%.2f")
                cur = p3.number_input("Current price (optional)", min_value=0.0, step=1.0, format="%.2f",
                                      help="Leave 0 to use the live price, or the price when added if offline.")
                c4, c5 = st.columns([1, 3])
                sell = c4.number_input("Sell target (optional)", min_value=0.0, step=1.0, format="%.2f")
                note = c5.text_input("Note (optional)")
                if st.form_submit_button("Add stock", type="primary"):
                    ticker = to_ticker(sym, exch) if sym.strip() else ""
                    if not ticker:
                        st.warning("Enter a symbol.")
                    elif not added or not buy:
                        st.warning("Enter the price when added and the price you want to buy at.")
                    elif any(w["ticker"] == ticker for w in items):
                        st.warning(f"{ticker} is already on this page.")
                    else:
                        w = {"ticker": ticker, "name": name.strip() or sym.strip().upper(), "added_price": added,
                             "buy": buy, "sell": sell or None, "note": note.strip(), "added_on": now_str()[:10],
                             "added_by": user["username"]}
                        set_current_price(w, cur or added)
                        save(items + [w], f"added {ticker}")
                        st.toast(f"Added {ticker}", icon="📈")
                        st.rerun()

    if not items:
        st.caption("No stocks on this page yet.")
        return

    # ---- live view
    near = st.sidebar.slider("'Near' threshold %", 1, 10, 3)
    quotes, failed, fetched = _quotes_for(w["ticker"] for w in items)
    _price_banner(quotes, failed, fetched)
    df = frame(items, quotes, near)
    c = st.columns(4)
    c[0].metric("Stocks", len(df))
    c[1].metric("🟢 In buy zone", int((df["Status"] == "🟢 Buy zone").sum()))
    c[2].metric("🟡 Near buy price", int((df["Status"] == "🟡 Near buy price").sum()))
    avg = df["Since added %"].dropna()
    c[3].metric("Avg change since added", f"{avg.mean():+.2f}%" if not avg.empty else "—")
    for _, r in df[df["Status"] == "🟢 Buy zone"].iterrows():
        st.success(f"🟢 **{r['Stock']}** is at {money(r['Price'], r['_cur'])} — at or below the buy price "
                   f"{money(r['Buy at'], r['_cur'])}")

    view = st.radio("View", ["Cards", "Table"], horizontal=True, key=f"view_{owner}")
    if view == "Cards":
        cols = st.columns(3)
        for i, (_, r) in enumerate(df.iterrows()):
            cur_sym = r["_cur"]
            with cols[i % 3].container(border=True):
                st.markdown(f"**{r['Stock']}**  \n:gray[{r['Ticker']} · {r['Source']}]")
                st.metric("Current price", money(r["Price"], cur_sym),
                          f"{r['Since added %']:+.2f}% since added" if pd.notna(r["Since added %"]) else None)
                a, b = st.columns(2)
                a.markdown(f":gray[Added at]  \n**{money(r['Added price'], cur_sym)}**")
                b.markdown(f":gray[Buy at]  \n**{money(r['Buy at'], cur_sym)}**")
                gap = r["Gap to buy %"]
                st.markdown(r["Status"] + (f" · {gap:+.1f}% from buy price" if pd.notna(gap) else ""))
                if len(r["Trend"]) > 1:
                    st.line_chart(pd.Series(r["Trend"]), height=80, x_label="", y_label="")
    else:
        st.dataframe(df.drop(columns=["Owner"]), hide_index=True, width="stretch", column_config=COLUMN_CONFIG)

    # ---- chart vs targets
    st.markdown("##### 🔍 Price vs targets")
    pick = st.selectbox("Stock", df["Ticker"], key=f"pick_{owner}",
                        format_func=lambda t: df.set_index("Ticker").loc[t, "Stock"])
    w = next(x for x in items if x["ticker"] == pick)
    q = quotes.get(pick)
    if q:
        chart = pd.DataFrame({"Current price": q["closes"]})
        if getattr(chart.index, "tz", None) is not None:
            chart.index = chart.index.tz_localize(None)
    else:
        hist = w.get("history", [])
        chart = pd.DataFrame({"Current price": [h["price"] for h in hist]}, index=pd.to_datetime([h["date"] for h in hist]))
    if len(chart):
        for col, key in (("Added price", "added_price"), ("Buy at", "buy"), ("Sell target", "sell")):
            if w.get(key):
                chart[col] = w[key]
        st.line_chart(chart, height=280)

    # ---- update / edit (editors only)
    if editable:
        with st.expander("✏️ Update prices & edit", expanded=not quotes):
            st.caption("Type today's price in **Current price** and press Save. Delete a row to remove a stock.")
            edit = st.data_editor(
                pd.DataFrame([{"ticker": x["ticker"], "name": x.get("name", ""), "added_price": x.get("added_price"),
                               "buy": x.get("buy"), "current": x.get("current"), "sell": x.get("sell"),
                               "note": x.get("note", "")} for x in items]),
                num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_{owner}",
                column_config={
                    "ticker": st.column_config.TextColumn("Ticker", disabled=True),
                    "name": st.column_config.TextColumn("Stock"),
                    "added_price": st.column_config.NumberColumn("Price when added", min_value=0, format="%.2f"),
                    "buy": st.column_config.NumberColumn("Buy at", min_value=0, format="%.2f"),
                    "current": st.column_config.NumberColumn("Current price", min_value=0, format="%.2f"),
                    "sell": st.column_config.NumberColumn("Sell target", min_value=0, format="%.2f"),
                    "note": st.column_config.TextColumn("Note")})
            if st.button("💾 Save changes", type="primary", key=f"save_{owner}"):
                by_ticker = {x["ticker"]: x for x in items}
                new = []
                for r in edit.dropna(subset=["ticker"]).to_dict("records"):
                    x = by_ticker.get(r["ticker"])
                    if x is None:
                        continue
                    for key in ("name", "added_price", "buy", "sell", "note"):
                        x[key] = None if pd.isna(r[key]) else r[key]
                    if pd.notna(r["current"]) and r["current"] and r["current"] != x.get("current"):
                        set_current_price(x, r["current"])
                    new.append(x)
                removed = len(items) - len(new)
                save(new, "updated prices/details" + (f", removed {removed}" if removed else ""))
                st.toast("Saved", icon="💾")
                st.rerun()


# ================================================================ sidebar account box
def sidebar_account():
    user = auth.current_user()
    with st.sidebar:
        st.markdown(f"**{user['icon']} {user['name']}**  \n:gray[{'Admin — can update every page' if is_admin(user) else 'Can update only your own page'}]")
        if st.button("🚪 Log out", width="stretch"):
            auth.logout()
            st.rerun()
        with st.expander("🔑 Change my password"):
            with st.form("change_pw", clear_on_submit=True):
                old = st.text_input("Current password", type="password")
                new = st.text_input("New password", type="password")
                new2 = st.text_input("Repeat new password", type="password")
                if st.form_submit_button("Change password"):
                    if not auth.verify(user["username"], old):
                        st.error("Current password is wrong.")
                    elif new != new2:
                        st.error("New passwords don't match.")
                    elif auth.validate_password(new):
                        st.error(auth.validate_password(new))
                    else:
                        auth.set_password(user["username"], new)
                        storage.audit(user, user["username"], "changed own password")
                        st.success("Password changed.")
        if is_admin(user):
            with st.expander("🛡️ Admin: reset a password"):
                with st.form("reset_pw", clear_on_submit=True):
                    target = st.selectbox("User", list(USERS), format_func=lambda u: USERS[u]["name"])
                    pw = st.text_input("New password", type="password")
                    if st.form_submit_button("Reset password"):
                        try:
                            auth.set_password(target, pw)
                            storage.audit(user, target, "password reset by admin")
                            st.success(f"Password reset for {USERS[target]['name']}.")
                        except ValueError as e:
                            st.error(str(e))
