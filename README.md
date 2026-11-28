# Stock Price Tracker

A multi-user Streamlit app for tracking stock prices against your buy price, with login and role-based access.

## Pages and permissions

| Page | Kalyan (admin) | Mahesh | Kasi |
|---|---|---|---|
| 📊 Consolidated (all portfolios) | view | view | view |
| 👑 Kalyan | **view + update** | view | view |
| 🧑‍💼 Mahesh | **view + update** | **view + update** | view |
| 🧑‍💻 Kasi | **view + update** | view | **view + update** |

- Everyone who is logged in can **view** every page.
- **Kalyan** (admin) can **update** every portfolio page and reset anyone's password.
- **Mahesh** and **Kasi** can update **only their own page**.
- Consolidated is a read-only overview. Updates are made on each person's page.

The rules are enforced in two places:
1. **The UI.** Add and edit controls only appear on pages you're allowed to update; other pages show "👁️ View only".
2. **Storage.** Every write goes through `storage.save_portfolio()`, which calls `permissions.require_edit()` and refuses with `PermissionDenied` otherwise, so a missed UI check still can't change someone else's data.

Every change is recorded in `data/audit.log` with who, when, which page and what was changed. Recent updates appear on the Consolidated page.

## Setup

Requires Python 3.10+.

```bash
cd stock_price_tracker
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

### Passwords (first run)

No passwords are shipped. Set them in one of two ways:

- **In the browser:** the first time the app opens, it shows a **first-time setup** screen to choose a password for Kalyan, Mahesh and Kasi (at least 8 characters each).
- **From a terminal:**

  ```bash
  python manage_users.py            # set every user's password
  python manage_users.py kasi       # set one user's password
  python manage_users.py --list     # see who has a password
  ```

Usernames are `kalyan`, `mahesh` and `kasi`. Once logged in:
- Anyone can change their own password with **🔑 Change my password** in the sidebar.
- Kalyan can reset any password with **🛡️ Admin: reset a password**.

How passwords are protected:
- They're stored only as PBKDF2-HMAC-SHA256 hashes, with a random salt and 310,000 iterations, in `data/credentials.json`.
- They're compared in constant time.
- After 5 failed logins, that browser session is locked out for 60 seconds.

> For use beyond your own machine or LAN, run it behind HTTPS (for example a reverse proxy) so passwords aren't sent in clear text.

## Tracking a stock

On your own page (or any page if you're the admin), open **➕ Add a stock**:

| Field | Meaning |
|---|---|
| Exchange + Symbol | NSE (`.NS`), BSE (`.BO`) or US. For example `RELIANCE`, `TCS` or `AAPL` |
| **Price when added** | The price on the day you add it |
| **Price I want to buy at** | Your target buy price |
| Current price | Optional. Fetched live; enter it yourself if live prices are unavailable |
| Sell target, Note | Optional |

Each stock then shows:
- **Current price**, with the change since you added it
- **Added at** and **Buy at**
- How far the price is from your buy price
- A status:
  - 🟢 **Buy zone**: at or below your buy price
  - 🟡 **Near**: within the threshold set in the sidebar (default 3%)
  - 🔴 **Wait**: further above your buy price
  - 🎯 **Sell target hit**

You can switch between card and table views. A chart shows the price against your added, buy and sell lines.

### Live prices

Prices come from Yahoo Finance through `yfinance` and are cached for 60 seconds. NSE/BSE quotes can be about 15 minutes delayed. If Yahoo is blocked (for example on an office network), the app says so and uses the last **current price entered** in **✏️ Update prices & edit**. Each saved price is kept as one point per day of history.

## Project structure

```
stock_price_tracker/
├── app.py                  entry point: login gate + navigation (st.navigation)
├── app_pages/              one file per page
│   ├── consolidated.py
│   ├── kalyan.py · mahesh.py · kasi.py
├── tracker/
│   ├── config.py           users, roles, paths  ← edit USERS to add people
│   ├── auth.py             hashing, login, lockout, session
│   ├── permissions.py      can_view / can_edit / require_edit
│   ├── storage.py          per-user portfolio JSON + audit log (permission-checked writes)
│   ├── prices.py           yfinance quotes, manual prices, status logic
│   └── views.py            page renderers + sidebar account box
├── manage_users.py         set or reset passwords from a terminal
├── requirements.txt
├── .streamlit/config.toml  theme
└── tests/run_tests.py      30 checks: permissions, login, lockout, each role, offline prices
```

Data is stored in `data/`, which is created on first run:
- `credentials.json`
- `portfolios/<user>.json`
- `audit.log`

## Adding a user

1. Add the user to `USERS` in `tracker/config.py`, for example `"ravi": {"name": "Ravi", "role": "user", "icon": "🙂"}`.
2. Copy `app_pages/kasi.py` to `app_pages/ravi.py` and change `"kasi"` to `"ravi"`.
3. Set their password: `python manage_users.py ravi`.

## Tests

```bash
python tests/run_tests.py
```

The tests use a temporary data folder, random throw-away passwords and a fake `yfinance`, so they never touch your data or the network.
