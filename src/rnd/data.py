"""SPY option chain snapshot and daily price history from yfinance, cached under data/.

The raw chain is cached once (data/chain_<date>.csv.gz) so every later run uses the same quotes.
A trimmed copy of the quotes actually used goes to reports/ so the repo can be rerun without data/.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from .config import ROOT

DATA = ROOT / "data"


def pick_expiries(expiries: list[str], asof: date, target_days: list[int]) -> list[str]:
    days = np.array([(date.fromisoformat(e) - asof).days for e in expiries])
    out = []
    for t in target_days:
        i = int(np.argmin(np.abs(days - t)))
        if expiries[i] not in out:
            out.append(expiries[i])
    return out


def chain(cfg: dict, refresh: bool = False) -> tuple[pd.DataFrame, dict]:
    """Return the quotes for the chosen expiries and a dict with the snapshot facts."""
    DATA.mkdir(exist_ok=True)
    cached = sorted(DATA.glob("chain_*.csv.gz"))
    snap = ROOT / "reports" / "spy_chain_snapshot.csv.gz"
    if not cached and snap.exists() and not refresh:       # a fresh clone: use the committed snapshot
        q = pd.read_csv(snap, parse_dates=["lastTradeDate"])
        meta = pd.read_json(ROOT / "reports" / "spy_chain_snapshot.json", typ="series").to_dict()
        return q, meta
    if cached and not refresh:
        q = pd.read_csv(cached[-1], parse_dates=["lastTradeDate"])
        meta = pd.read_json(cached[-1].with_suffix("").with_suffix(".json"), typ="series").to_dict()
        return q, meta
    import yfinance as yf
    tk = yf.Ticker(cfg["application"]["underlying"])
    hist = tk.history(period="10d", auto_adjust=False)
    asof = hist.index[-1].date()
    spot = float(hist["Close"].iloc[-1])
    exps = pick_expiries(list(tk.options), asof, cfg["application"]["target_days"])
    parts = []
    for e in exps:
        oc = tk.option_chain(e)
        for side, df in (("call", oc.calls), ("put", oc.puts)):
            df = df[["strike", "bid", "ask", "lastPrice", "volume", "openInterest", "lastTradeDate"]].copy()
            df["type"], df["expiry"] = side, e
            parts.append(df)
    q = pd.concat(parts, ignore_index=True)
    meta = {"asof": asof.isoformat(), "spot": spot, "expiries": exps}
    tag = asof.isoformat()
    q.to_csv(DATA / f"chain_{tag}.csv.gz", index=False)
    pd.Series(meta).to_json(DATA / f"chain_{tag}.json")
    return q, meta


def history(cfg: dict, asof: str, refresh: bool = False) -> pd.DataFrame:
    """Daily closes from history_start to the snapshot date: 'close' (price only, the quantity the options pay on)
    and 'adj' (dividends reinvested, used for realized volatility)."""
    p = DATA / "spy_prices.csv.gz"
    if p.exists() and not refresh:
        df = pd.read_csv(p, index_col=0, parse_dates=True)
    else:
        import yfinance as yf
        raw = yf.download(cfg["application"]["underlying"], start=cfg["application"]["history_start"],
                          auto_adjust=False, progress=False)
        df = pd.DataFrame({"close": raw["Close"].squeeze(), "adj": raw["Adj Close"].squeeze()})
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.to_csv(p)
    return df.loc[:asof]


def tbills(cfg: dict, asof: str, refresh: bool = False) -> dict:
    """Latest T-bill discount yields on or before the snapshot date from FRED (no key needed), as
    continuously compounded rates keyed by maturity in days. Malz uses T-bill yields as the financing rate."""
    out = {}
    for sid, days in cfg["post_hoc"]["rate_series"].items():
        p = DATA / f"fred_{sid}.csv"
        if refresh or not p.exists():
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
            pd.read_csv(url).to_csv(p, index=False)
        s = pd.read_csv(p)
        s.columns = ["date", "y"]
        s["y"] = pd.to_numeric(s["y"], errors="coerce")
        s = s.dropna()
        s = s[s["date"] <= asof].iloc[-1]
        d = s["y"] / 100
        out[days] = {"series": sid, "date": s["date"], "discount_yield": float(d),
                     "r": float(-np.log(1 - d * days / 360) * 365 / days)}
    return out


def rate_for(rates: dict, days: int) -> float:
    k = sorted(rates)
    return float(np.interp(days, k, [rates[i]["r"] for i in k]))
