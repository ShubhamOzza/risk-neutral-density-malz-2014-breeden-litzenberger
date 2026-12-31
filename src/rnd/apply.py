"""Malz's method applied to one SPY option chain snapshot, one expiry at a time.

Steps per expiry: clean quotes -> forward and discount factor from put-call parity -> Black implied vols of the
out-of-the-money quotes -> clamped spline on the smile (x = strike / spot, as in Malz Sect. 3.1) -> call valuation
function -> finite differences -> checks (mass, mean, model-free bounds, held-out repricing, step size).
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import malz


def clean(q: pd.DataFrame, a: dict) -> pd.DataFrame:
    q = q.copy()
    q["mid"] = (q["bid"] + q["ask"]) / 2
    ok = (q["bid"] >= a["min_bid"]) & (q["ask"] > q["bid"]) & ((q["ask"] - q["bid"]) / q["mid"] <= a["max_rel_spread"])
    return q[ok].reset_index(drop=True)


def parity(c: pd.DataFrame, p: pd.DataFrame, spot: float, band: float) -> dict:
    """OLS of C - P on K over strikes quoted on both sides within the band: C - P = DF F - DF K."""
    m = c.merge(p, on="strike", suffixes=("_c", "_p"))
    m = m[(m["strike"] - spot).abs() <= band * spot]
    y, k = (m["mid_c"] - m["mid_p"]).to_numpy(), m["strike"].to_numpy()
    b, a0 = np.polyfit(k, y, 1)
    DF = -b
    resid = y - (a0 + b * k)
    return {"DF": float(DF), "F": float(a0 / DF), "n": int(len(m)),
            "r2": float(1 - resid.var() / y.var()), "max_abs_resid": float(np.abs(resid).max())}


def parity_forward(c: pd.DataFrame, p: pd.DataFrame, spot: float, band: float, DF: float) -> dict:
    """Post hoc forward: median of K + (C - P) / DF over the parity band, with DF taken from T-bills."""
    m = c.merge(p, on="strike", suffixes=("_c", "_p"))
    m = m[(m["strike"] - spot).abs() <= band * spot]
    f = m["strike"].to_numpy() + (m["mid_c"] - m["mid_p"]).to_numpy() / DF
    F = float(np.median(f))
    return {"F": F, "n": int(len(m)), "mad": float(np.median(np.abs(f - F)))}


def otm_smile(c: pd.DataFrame, p: pd.DataFrame, F: float, DF: float, tau: float) -> pd.DataFrame:
    puts = p[p["strike"] < F].assign(call=False)
    calls = c[c["strike"] >= F].assign(call=True)
    s = pd.concat([puts, calls]).sort_values("strike").reset_index(drop=True)
    s["iv"] = [malz.implied_vol(m, F, k, tau, DF, call=cl) for m, k, cl in zip(s["mid"], s["strike"], s["call"])]
    s = s.dropna(subset=["iv"]).reset_index(drop=True)
    # the call value at each strike (puts converted by parity), for the model-free bounds
    s["call_mid"] = np.where(s["call"], s["mid"], s["mid"] + DF * (F - s["strike"]))
    return s


def _local_residuals(x: np.ndarray, iv: np.ndarray, window: int, deg: int) -> np.ndarray:
    n = len(x)
    res = np.empty(n)
    for i in range(n):
        lo, hi = max(0, i - window), min(n, i + window + 1)
        idx = [j for j in range(lo, hi) if j != i]
        res[i] = iv[i] - np.polyfit(x[idx] - x[i], iv[idx], deg)[-1]
    return res


def screen(s: pd.DataFrame, window: int, z: float, floor: float, deg: int = 2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Post hoc: fit a polynomial of degree `deg` to the implied vols of the `window` nearest quotes on each side (the
    quote itself left out). If the worst quote sits more than z robust standard deviations (plus a floor) off its fit,
    drop it and refit; repeat until none does. Dropping one quote at a time keeps a stale quote from dragging its
    neighbours out with it. Returns (kept, dropped)."""
    x, iv = s["strike"].to_numpy(float), s["iv"].to_numpy(float)
    keep = np.ones(len(x), bool)
    while keep.sum() > 2 * window + 2:
        k = np.flatnonzero(keep)
        res = _local_residuals(x[k], iv[k], window, deg)
        bar = z * 1.4826 * np.median(np.abs(res)) + floor
        worst = int(np.argmax(np.abs(res)))
        if abs(res[worst]) <= bar:
            break
        keep[k[worst]] = False
    return s[keep].reset_index(drop=True), s[~keep].reset_index(drop=True)


def thin(s: pd.DataFrame, spot: float, step: float) -> pd.DataFrame:
    """Post hoc: one knot per `step` of strike / spot (the quote nearest each grid point), both end quotes kept.
    Malz's vendor smiles come at this kind of spacing; a spline through every $1 strike turns penny noise into
    wiggles in the density."""
    x = (s["strike"] / spot).to_numpy()
    g = np.arange(np.ceil(x.min() / step) * step, x.max() + 1e-9, step)
    idx = sorted({int(np.argmin(np.abs(x - v))) for v in g} | {0, len(x) - 1})
    return s.iloc[idx].reset_index(drop=True)


def call_function(x, vol, S, F, DF, tau):
    smile = malz.clamped_smile(x, vol)
    return lambda K: malz.black_call(F, np.asarray(K, float), tau, smile(np.asarray(K, float) / S), DF)


def density(call_fn, F, DF, tau, D, grid):
    r = -np.log(DF) / tau
    K = F * grid
    pdf = malz.pdf(call_fn, K, D, r, tau)
    cdf = malz.cdf(call_fn, K, D, r, tau)
    mass = np.trapezoid(pdf, K)
    mean = np.trapezoid(K * pdf, K) / mass
    lr = np.log(K / F)
    m1 = np.trapezoid(lr * pdf, K) / mass
    var = np.trapezoid((lr - m1) ** 2 * pdf, K) / mass
    skew = np.trapezoid((lr - m1) ** 3 * pdf, K) / mass / var ** 1.5
    kurt = np.trapezoid((lr - m1) ** 4 * pdf, K) / mass / var ** 2 - 3
    neg = float(-np.trapezoid(np.minimum(pdf, 0), K)) + 0.0     # + 0.0 turns -0.0 into 0.0
    return {"K": K, "pdf": pdf, "cdf": cdf, "mass": float(mass), "neg_mass": neg, "mean": float(mean), "rn_vol": float(np.sqrt(var / tau)),
            "skew": float(skew), "exkurt": float(kurt), "min_pdf": float(pdf.min()), "r": float(r)}


def holdout(s: pd.DataFrame, S, F, DF, tau, knots: pd.DataFrame | None = None) -> dict:
    """Registered: fit the spline on even-indexed strikes and price the odd ones. Post hoc (knots given): price every
    quote that is not a knot. Inside the bid-ask spread counts as a hit."""
    if knots is None:
        fit, test = s.iloc[::2], s.iloc[1::2]
    else:
        fit, test = knots, s[~s["strike"].isin(knots["strike"])]
    test = test[(test["strike"] > fit["strike"].min()) & (test["strike"] < fit["strike"].max())]
    call_fn = call_function(fit["strike"] / S, fit["iv"], S, F, DF, tau)
    model_call = call_fn(test["strike"].to_numpy())
    model = np.where(test["call"], model_call, model_call - DF * (F - test["strike"]))
    inside = (model >= test["bid"].to_numpy() - 1e-9) & (model <= test["ask"].to_numpy() + 1e-9)
    half = (test["ask"] - test["bid"]).to_numpy() / 2
    return {"n": int(len(test)), "share_inside": float(inside.mean()),
            "err_halfspreads": ((model - test["mid"].to_numpy()) / half).tolist(), "x": (test["strike"] / S).tolist()}


def one_expiry(q: pd.DataFrame, expiry: str, asof: str, spot: float, cfg: dict, r_tbill: float,
               screened: bool = False) -> dict:
    a, mcfg = cfg["application"], cfg["method"]
    tau = (date.fromisoformat(expiry) - date.fromisoformat(asof)).days / 365
    e = clean(q[q["expiry"] == expiry], a)
    c, p = e[e["type"] == "call"], e[e["type"] == "put"]
    par = parity(c, p, spot, a["parity_band"])               # the registered estimate, kept for the record
    DF = float(np.exp(-r_tbill * tau))
    pf = parity_forward(c, p, spot, a["parity_band"], DF)
    F = pf["F"]
    s = otm_smile(c, p, F, DF, tau)
    dropped = s.iloc[0:0]
    knots = s
    if screened:
        sc = cfg["post_hoc"]["iv_screen"]
        s, dropped = screen(s, sc["window"], sc["z"], sc["floor"], sc["deg"])
        knots = thin(s, spot, cfg["post_hoc"]["knot_step"])
    call_fn = call_function(knots["strike"] / spot, knots["iv"], spot, F, DF, tau)
    grid = np.linspace(mcfg["grid_lo"], mcfg["grid_hi"], mcfg["grid_n"])
    d = density(call_fn, F, DF, tau, mcfg["delta_step"] * F, grid)
    # model-free bounds from the observed call values (Malz p.12) against the spline-based Pi at the data strikes
    lo, up = malz.bounds(knots["strike"], knots["call_mid"], d["r"], tau)
    Pi_data = malz.cdf(call_fn, knots["strike"].to_numpy(), mcfg["delta_step"] * F, d["r"], tau)
    inb = (Pi_data >= lo - 1e-12) & (Pi_data <= up + 1e-12)
    crossed = lo > up
    # step-size scan: Malz picks the smallest step that keeps the density non-negative
    scan = {}
    for st in mcfg["delta_grid"]:
        dd = density(call_fn, F, DF, tau, st * F, grid)
        scan[st] = {"min_pdf": dd["min_pdf"], "neg_mass": dd["neg_mass"], "mass": dd["mass"], "rn_vol": dd["rn_vol"],
                    "skew": dd["skew"]}
    nonneg = [st for st in mcfg["delta_grid"] if scan[st]["min_pdf"] >= -1e-12]
    shock_K = spot * (1 + a["tail_shock"])
    tail = float(malz.cdf(call_fn, np.array([shock_K]), mcfg["delta_step"] * F, d["r"], tau)[0])
    atm_iv = float(malz.clamped_smile(knots["strike"] / spot, knots["iv"])(F / spot))
    # Malz's Figure 3 lower panel: the first percentile of the price return (99% VaR of a long position)
    cdf_run = np.maximum.accumulate(d["cdf"])
    var99 = float(1 - np.interp(0.01, cdf_run, d["K"]) / spot)
    mode_K = float(d["K"][int(np.argmax(d["pdf"]))])
    iv75 = float(malz.clamped_smile(knots["strike"] / spot, knots["iv"])(0.75))
    return {"expiry": expiry, "days": int(round(tau * 365)), "tau": tau, "spot": spot, "F": F, "DF": DF,
            "r": d["r"], "q": d["r"] - np.log(F / spot) / tau, "parity": par, "parity_forward": pf, "n_quotes": int(len(s)),
            "x_min": float(s["strike"].min() / spot), "x_max": float(s["strike"].max() / spot),
            "delta_lo": float(malz.bs_delta(spot, s["strike"].iloc[0], tau, s["iv"].iloc[0], d["r"], d["r"] - np.log(F / spot) / tau)),
            "delta_hi": float(malz.bs_delta(spot, s["strike"].iloc[-1], tau, s["iv"].iloc[-1], d["r"], d["r"] - np.log(F / spot) / tau)),
            "atm_iv": atm_iv, "mass": d["mass"], "mean": d["mean"], "mean_err": d["mean"] / F - 1,
            "rn_vol": d["rn_vol"], "skew": d["skew"], "exkurt": d["exkurt"], "min_pdf": d["min_pdf"],
            "neg_mass": d["neg_mass"], "min_pdf_rel_peak": d["min_pdf"] / float(d["pdf"].max()), "n_dropped": int(len(dropped)),
            "bounds_share": float(inb.mean()), "bounds_crossed": int(crossed.sum()), "bounds_n": int(len(inb)),
            "bounds_share_uncrossed": float(inb[~crossed].mean()) if (~crossed).any() else float("nan"),
            "holdout": holdout(s, spot, F, DF, tau, None if not screened else knots), "scan": scan, "n_knots": int(len(knots)),
            "smallest_nonneg_step": min(nonneg) if nonneg else None, "tail_prob": tail, "var99": var99, "mode_over_F": mode_K / F - 1, "iv_at_075": iv75,
            "smile": s[["strike", "iv", "call", "bid", "ask", "mid", "call_mid"]], "dropped": dropped,
            "knots": knots[["strike", "iv", "call", "bid", "ask", "mid", "call_mid"]], "density": d,
            "call_fn": call_fn}


def spy_table1(r: dict, X: list[float], step: float) -> pd.DataFrame:
    """Malz's Table 1 diagnostics for one SPY expiry at his nine moneyness levels, using the quote nearest each level."""
    s, S, tau, F = r["smile"], r["spot"], r["tau"], r["F"]
    x = (s["strike"] / S).to_numpy()
    rows = s.iloc[[int(np.argmin(np.abs(x - v))) for v in X]].reset_index(drop=True)
    K, iv = rows["strike"].to_numpy(), rows["iv"].to_numpy()
    q = r["q"]
    atm = malz.bs_vega(S, S, tau, float(malz.clamped_smile(x, s["iv"])(1.0)), r["r"], q)
    lo, up = malz.bounds(K, rows["call_mid"].to_numpy(), r["r"], tau)
    Pi = malz.cdf(r["call_fn"], K, step * F, r["r"], tau)
    return pd.DataFrame({"X": X, "strike": K, "vol": iv * 100, "call": rows["call_mid"].to_numpy(),
                         "delta": malz.bs_delta(S, K, tau, iv, r["r"], q), "vega_ratio": malz.bs_vega(S, K, tau, iv, r["r"], q) / atm,
                         "lower": lo, "upper": up, "Pi": Pi, "in_bounds": (Pi >= lo) & (Pi <= up)})


def historical_tail(px: pd.DataFrame, days: int, shock: float) -> dict:
    """Share of overlapping windows of the same calendar length in which the price fell by |shock| or more."""
    c = px["close"]
    fwd = c.reindex(c.index + pd.Timedelta(days=days), method="ffill")
    fwd.index = c.index
    ok = c.index + pd.Timedelta(days=days) <= c.index[-1]
    ret = fwd[ok].to_numpy() / c[ok].to_numpy() - 1
    hit = ret <= shock
    years = sorted({int(y) for y in c.index[ok][hit].year})
    return {"freq": float(hit.mean()), "n": int(ok.sum()), "start": str(c.index[0].date()),
            "end": str(c.index[ok][-1].date()), "years": years, "years_str": ", ".join(map(str, years))}


def realized_vol(px: pd.DataFrame, n: int = 252) -> float:
    lr = np.log(px["adj"]).diff().dropna().iloc[-n:]
    return float(lr.std() * np.sqrt(252))


def synthetic(cfg: dict) -> dict:
    """Flat 20% smile: the method must return the lognormal density."""
    sy, mcfg = cfg["application"]["synthetic"], cfg["method"]
    F, sig, tau = sy["F"], sy["sigma"], sy["tau"]
    lo, hi, st = sy["strikes"]
    k = np.arange(lo, hi + st / 2, st)
    call_fn = call_function(k / F, np.full(len(k), sig), F, F, 1.0, tau)
    grid = np.linspace(mcfg["grid_lo"], mcfg["grid_hi"], mcfg["grid_n"])
    d = density(call_fn, F, 1.0, tau, mcfg["delta_step"] * F, grid)
    K = d["K"]
    m = -0.5 * sig ** 2 * tau
    true = norm.pdf(np.log(K / F), m, sig * np.sqrt(tau)) / K
    return {"max_err_rel_peak": float(np.abs(d["pdf"] - true).max() / true.max()), "mass": d["mass"],
            "rn_vol": d["rn_vol"], "K": K, "pdf": d["pdf"], "true": true}
