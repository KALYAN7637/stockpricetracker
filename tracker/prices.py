"""Stock prices via yfinance (cached 60 s) with a manual-price fallback, plus status logic.

Each stock tracks three prices:
  added_price — price when it was added (entered)
  buy         — price you want to buy at (entered)
  current     — live yfinance price; falls back to the last price entered manually
"""
from datetime import datetime

import pandas as pd
import streamlit as st

EXCHANGES = {"NSE (India)": ".NS", "BSE (India)": ".BO", "US / other (no suffix)": ""}
CURRENCY = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}
STATUSES = ["🟢 Buy zone", "🟡 Near buy price", "🔴 Wait", "🎯 Sell target hit", "⚪ No price"]


def money(v, cur=""):
    if v is None or pd.isna(v):
        return "—"
    return f"{CURRENCY.get(cur, '')}{v:,.2f}"


def to_ticker(symbol, exchange):
    s = symbol.strip().upper()
    return s if "." in s or "^" in s else s + EXCHANGES[exchange]


def guess_currency(ticker):
    return "INR" if ticker.upper().endswith((".NS", ".BO")) else ""


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


@st.cache_data(ttl=60, show_spinner="Fetching live prices…")
def fetch_quotes(tickers):
    """Return ({ticker: quote}, [failed], fetched_at). Quote: price, prev, currency, hi, lo, closes."""
    try:
        import yfinance as yf
    except ImportError:
        return {}, list(tickers), "yfinance not installed"
    out, failed = {}, []
    for t in tickers:
        try:
            tk = yf.Ticker(t)
            closes = tk.history(period="6mo", interval="1d", auto_adjust=False)["Close"].dropna()
            if closes.empty:
                raise ValueError("no data")
            fi = tk.fast_info

            def g(key):
                try:
                    v = fi[key]
                    return v if v is None or isinstance(v, str) else float(v)
                except Exception:
                    return None

            out[t] = {"price": g("lastPrice") or float(closes.iloc[-1]),
                      "prev": g("previousClose") or (float(closes.iloc[-2]) if len(closes) > 1 else None),
                      "currency": g("currency") or "", "hi": g("yearHigh") or float(closes.max()),
                      "lo": g("yearLow") or float(closes.min()), "closes": closes}
        except Exception:
            failed.append(t)
    return out, failed, datetime.now().strftime("%H:%M:%S")


def set_current_price(item, price, when=None):
    """Store a manually entered current price and keep one history point per day."""
    when = when or now_str()
    item["current"] = float(price)
    item["current_at"] = when
    day = when[:10]
    item["history"] = [h for h in item.get("history", []) if h["date"] != day] + [{"date": day, "price": float(price)}]


def status(price, buy, sell, near_pct):
    if price is None:
        return "⚪ No price"
    if sell and price >= sell:
        return "🎯 Sell target hit"
    if buy and price <= buy:
        return "🟢 Buy zone"
    if buy and (price - buy) / buy * 100 <= near_pct:
        return "🟡 Near buy price"
    return "🔴 Wait"


COLS = ["Owner", "Stock", "Ticker", "Added price", "Buy at", "Price", "Since added %", "Gap to buy %", "Status",
        "Source", "Day %", "Sell at", "52W low", "52W high", "Trend", "Note", "_cur"]


def frame(items, quotes, near_pct=3, owner=""):
    rows = []
    for w in items:
        q = quotes.get(w["ticker"], {})
        live = q.get("price")
        price = live if live is not None else (w.get("current") or None)
        added, buy, sell = w.get("added_price") or None, w.get("buy") or None, w.get("sell") or None
        prev = q.get("prev") if live is not None else None
        source = "🟢 live" if live is not None else (f"✍️ entered {w.get('current_at', '')}" if price else "—")
        rows.append({
            "Owner": owner, "Stock": w.get("name") or w["ticker"], "Ticker": w["ticker"],
            "Added price": added, "Buy at": buy, "Price": price,
            "Since added %": (price - added) / added * 100 if price and added else None,
            "Gap to buy %": (price - buy) / buy * 100 if price and buy else None,
            "Status": status(price, buy, sell, near_pct), "Source": source,
            "Day %": (price - prev) / prev * 100 if price and prev else None,
            "Sell at": sell, "52W low": q.get("lo"), "52W high": q.get("hi"),
            "Trend": q["closes"].tolist() if "closes" in q else [h["price"] for h in w.get("history", [])],
            "Note": w.get("note", ""), "_cur": q.get("currency") or guess_currency(w["ticker"]),
        })
    return pd.DataFrame(rows, columns=COLS)


COLUMN_CONFIG = {
    "Added price": st.column_config.NumberColumn(format="%.2f"),
    "Buy at": st.column_config.NumberColumn(format="%.2f"),
    "Price": st.column_config.NumberColumn("Current price", format="%.2f"),
    "Since added %": st.column_config.NumberColumn(format="%+.2f%%"),
    "Gap to buy %": st.column_config.NumberColumn(format="%+.1f%%", help="How far the current price is above your buy price"),
    "Day %": st.column_config.NumberColumn(format="%+.2f%%"),
    "Sell at": st.column_config.NumberColumn(format="%.2f"),
    "52W low": st.column_config.NumberColumn(format="%.2f"),
    "52W high": st.column_config.NumberColumn(format="%.2f"),
    "Trend": st.column_config.LineChartColumn("Trend"),
    "_cur": None,
}
