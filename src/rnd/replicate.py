"""Recompute Malz (2014) Table 1 from its printed inputs and compare cell by cell."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from . import malz

COLS = ["call", "delta", "vega_ratio", "lower", "upper", "Pi"]


def _infer_rates(S, X, vol, calls, tau):
    """r and q by least squares on the printed call values (used where no rates are printed)."""
    def resid(p):
        return (malz.bs_call(S, X, tau, vol, p[0], p[1]) - calls) / np.maximum(calls, 1.0)
    sol = least_squares(resid, x0=[0.01, 0.02], bounds=([-0.05, -0.05], [0.2, 0.2]))
    return float(sol.x[0]), float(sol.x[1]), float(np.abs(sol.fun).max())


def one_date(rows: list[dict], inputs: dict | None, tau: float, step: float, infer: bool = False) -> dict:
    t = pd.DataFrame(rows)
    X = t["X"].to_numpy()
    vol = t["vol"].to_numpy() / 100
    if inputs is not None and not infer:
        S, r, q = inputs["S"], inputs["r"], inputs["q"]
        inferred = None
    else:
        S = inputs["S"] if inputs is not None else float(t.loc[t["X"] == 1.0, "SX"].iloc[0])
        r, q, fit = _infer_rates(S, S * X, vol, t["call"].to_numpy(), tau)
        inferred = {"r": r, "q": q, "max_rel_resid": fit}
    K = S * X
    F = S * np.exp((r - q) * tau)
    calls = malz.bs_call(S, K, tau, vol, r, q)
    delta = malz.bs_delta(S, K, tau, vol, r, q)
    vega = malz.bs_vega(S, K, tau, vol, r, q)
    atm = malz.bs_vega(S, S, tau, vol[X == 1.0][0], r, q)
    lower, upper = malz.bounds(K, calls, r, tau)
    smile = malz.clamped_smile(X, vol)
    call_fn = lambda k: malz.bs_call(S, k, tau, smile(np.asarray(k) / S), r, q)  # noqa: E731
    Pi = malz.cdf(call_fn, K, step * F, r, tau)
    mine = pd.DataFrame({"X": X, "call": calls, "delta": delta, "vega_ratio": vega / atm,
                         "lower": lower, "upper": upper, "Pi": Pi})
    out = {"S": S, "r": r, "q": q, "F": F, "inferred": inferred, "mine": mine, "paper": t}
    if inputs is not None and not infer:
        out["implied_tau"] = float(np.log(inputs["F"] / S) / (r - q))
    return out


def compare(res: dict, tol: dict) -> dict:
    p, m = res["paper"], res["mine"]
    err = {}
    for c in COLS:
        d = (m[c] - p[c]).to_numpy()
        if c == "call":
            small = p[c].to_numpy() < 2
            ok = np.where(small, np.abs(d) <= tol["call_abs_small"], np.abs(d) / p[c].to_numpy() <= tol["call_rel"])
            err[c] = {"max_abs": float(np.abs(d).max()), "max_rel": float(np.max(np.abs(d[~small]) / p[c].to_numpy()[~small])),
                      "all_ok": bool(ok.all()), "n_ok": int(ok.sum())}
        else:
            key = {"lower": "bounds", "upper": "bounds", "Pi": "pi"}.get(c, c)
            ok = np.abs(d) <= tol[key]
            err[c] = {"max_abs": float(np.abs(d).max()), "all_ok": bool(ok.all()), "n_ok": int(ok.sum())}
    err["pi_in_bounds"] = bool(((m["Pi"] >= m["lower"] - 1e-12) & (m["Pi"] <= m["upper"] + 1e-12)).all())
    return err


def run(cfg: dict, targets: dict) -> dict:
    rc = cfg["replication"]
    t1 = targets["table1"]
    out = {}
    for d in rc["dates"]:
        res = one_date(t1["rows"][d], t1["inputs"].get(d), rc["tenor"], cfg["method"]["delta_step"])
        res["errors"] = compare(res, rc["tol"])
        out[d] = res
    # post hoc (not pre-registered): the 2008 footnote rates miss the printed calls, so fit r and q
    # from the calls the same way as for 2014 and see whether every cell then matches
    for d, inp in t1["inputs"].items():
        if d in rc["dates"]:
            res = one_date(t1["rows"][d], inp, rc["tenor"], cfg["method"]["delta_step"], infer=True)
            res["errors"] = compare(res, rc["tol"])
            out[d + "_fitted"] = res
    # the p.13 smile (21Dec2012) has printed inputs but no printed outputs: computed for the figure only
    sm = targets["smile_21Dec2012"]
    rows = [{"X": m / 100, "SX": t1["inputs"]["21Dec2012"]["S"] * m / 100, "vol": v, "call": np.nan, "delta": np.nan,
             "vega_ratio": np.nan, "lower": np.nan, "upper": np.nan, "Pi": np.nan}
            for m, v in zip(sm["moneyness"], sm["vol"])]
    out["21Dec2012"] = one_date(rows, t1["inputs"]["21Dec2012"], rc["tenor"], cfg["method"]["delta_step"])
    return out
