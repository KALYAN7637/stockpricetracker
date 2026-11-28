"""Offline stand-in for yfinance used by the tests. Set FAKE_YF_FAIL=1 to simulate no connection."""
import os

import numpy as np
import pandas as pd

PRICES = {"RELIANCE.NS": 1250.0, "TCS.NS": 3400.0, "AAPL": 230.0}


class Ticker:
    def __init__(self, t):
        self.t = t

    def history(self, **_):
        if os.environ.get("FAKE_YF_FAIL") or self.t not in PRICES:
            raise RuntimeError("simulated network error")
        idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=120, freq="B", tz="Asia/Kolkata")
        p = PRICES[self.t]
        return pd.DataFrame({"Close": np.linspace(p * 0.9, p, 120)}, index=idx)

    @property
    def fast_info(self):
        p = PRICES[self.t]
        return {"lastPrice": p, "previousClose": p * 0.99, "currency": "USD" if self.t == "AAPL" else "INR",
                "yearHigh": p * 1.2, "yearLow": p * 0.8}
