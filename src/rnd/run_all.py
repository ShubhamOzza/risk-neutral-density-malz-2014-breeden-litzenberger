"""One run: Table 1 replication, the SPY application (registered and screened), checks, claims, results.json, figures.

    PYTHONPATH=src python -m rnd.run_all
"""
from __future__ import annotations

import datetime as dt
import json
import time

import numpy as np
import pandas as pd

from . import apply, data, replicate
from .config import ROOT, load_config, load_targets

REPORTS = ROOT / "reports"
COLS = ["call", "delta", "vega_ratio", "lower", "upper", "Pi"]
NAMES = {"call": "Call value", "delta": "Delta", "vega_ratio": "Vega / ATM vega", "lower": "Lower bound",
         "upper": "Upper bound", "Pi": "Pi(X)"}


def _r(x):
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, pd.Timestamp):
        return str(x)
    raise TypeError(type(x))


def _days(expiry: str, asof: str) -> int:
    return (dt.date.fromisoformat(expiry) - dt.date.fromisoformat(asof)).days


def summarise_expiry(r: dict) -> dict:
    keep = ["expiry", "days", "tau", "F", "DF", "r", "q", "n_quotes", "n_dropped", "n_knots", "x_min", "x_max", "delta_lo",
            "delta_hi", "atm_iv", "mass", "mean", "mean_err", "rn_vol", "skew", "exkurt", "min_pdf", "min_pdf_rel_peak",
            "neg_mass", "bounds_share", "bounds_crossed", "bounds_n", "bounds_share_uncrossed", "smallest_nonneg_step",
            "tail_prob", "var99", "mode_over_F", "iv_at_075", "parity", "parity_forward"]
    out = {k: r[k] for k in keep}
    out["holdout_n"], out["holdout_share"] = r["holdout"]["n"], r["holdout"]["share_inside"]
    out["scan"] = {str(k): v for k, v in r["scan"].items()}
    return out


def claims(rep: dict, app: dict, hist: dict, rv: float, syn: dict, cfg: dict) -> dict:
    c = cfg["claims"]
    dates = cfg["replication"]["dates"]
    reg = app["registered"]
    t91 = min(reg, key=lambda e: abs(reg[e]["days"] - cfg["post_hoc"]["table1_expiry_days"]))
    return {
        "call_values": all(rep[d]["errors"]["call"]["all_ok"] for d in dates),
        "deltas": all(rep[d]["errors"]["delta"]["all_ok"] for d in dates),
        "vega_ratios": all(rep[d]["errors"]["vega_ratio"]["all_ok"] for d in dates),
        "bounds": all(rep[d]["errors"]["lower"]["all_ok"] and rep[d]["errors"]["upper"]["all_ok"] for d in dates),
        "pi_values": all(rep[d]["errors"]["Pi"]["all_ok"] for d in dates),
        "pi_in_bounds": all(rep[d]["errors"]["pi_in_bounds"] for d in dates),
        "density_mass": all(abs(v["mass"] - 1) <= c["density_mass_tol"] for v in reg.values()),
        "mean_forward": all(abs(v["mean_err"]) <= c["mean_forward_tol"] for v in reg.values()),
        "bounds_share": all(v["bounds_share"] >= c["bounds_share_min"] for v in reg.values()),
        "holdout": all(v["holdout_share"] >= c["holdout_share_min"] for v in reg.values()),
        "rnd_left_skew": all(v["skew"] < 0 for v in reg.values()),
        "tail_above_history": reg[t91]["tail_prob"] > hist[t91]["freq"],
        "rn_vol_above_realized": all(v["rn_vol"] > rv for v in reg.values()),
        "synthetic": syn["max_err_rel_peak"] <= c["synthetic_max_err"],
    }


CLAIM_TEXT = {
    "call_values": "Table 1 call values within 0.5% (0.01 below 2), both dates",
    "deltas": "Table 1 deltas within {d:.3f}, both dates",
    "vega_ratios": "Table 1 vega ratios within {v:.3f}, both dates",
    "bounds": "Table 1 model-free bounds within {b:.3f}, both dates",
    "pi_values": "Table 1 spline Pi(X) within {p:.3f}, both dates",
    "pi_in_bounds": "My Pi(X) inside my own bounds at every Table 1 strike, both dates",
    "density_mass": "SPY density integrates to 1 within {density_mass_tol}, every expiry",
    "mean_forward": "SPY density mean within {mean_forward_tol:.2%} of the forward, every expiry",
    "bounds_share": "SPY Pi(X) inside the model-free bounds at {bounds_share_min:.0%} of quoted strikes, every expiry",
    "holdout": "Held-out SPY quotes repriced inside the bid-ask spread at {holdout_share_min:.0%} or more, every expiry",
    "rnd_left_skew": "SPY risk-neutral density skewed left, every expiry",
    "tail_above_history": "Risk-neutral chance of a 20% fall (3-month) above its historical frequency",
    "rn_vol_above_realized": "Risk-neutral volatility above trailing one-year realized volatility, every expiry",
    "synthetic": "Flat-smile test returns the lognormal density within {synthetic_max_err:.0%} of its peak",
}


def rep_table(res: dict) -> dict:
    p, m = res["paper"], res["mine"]
    rows = []
    for i in range(len(p)):
        row = {"X": f"{p['X'].iloc[i]:.3f}"}
        for c in ["call", "delta", "vega_ratio", "lower", "upper", "Pi"]:
            f = "{:.4f}"
            row[f"{NAMES[c]} paper"] = f.format(p[c].iloc[i])
            row[f"{NAMES[c]} mine"] = f.format(m[c].iloc[i])
        rows.append(row)
    cols = ["X"] + [f"{NAMES[c]} {w}" for c in ["call", "delta", "vega_ratio", "lower", "upper", "Pi"] for w in ("paper", "mine")]
    return {"columns": cols, "rows": rows}


def tables(rep, app, spy_t1, hist, rv, cl, cfg, tg) -> dict:
    t = {}
    for d in cfg["replication"]["dates"]:
        t[f"rep_{d}"] = rep_table(rep[d])
    err_rows = []
    for key, lab in [("07Aug2008", "7 Aug 2008, footnote rates (registered)"),
                     ("07Aug2008_fitted", "7 Aug 2008, rates fitted to the calls (post hoc)"),
                     ("04Apr2014", "4 Apr 2014, rates fitted to the calls (registered)")]:
        e = rep[key]["errors"]
        err_rows.append({"Date and inputs": lab, "r": f"{rep[key]['r']:.4%}", "q": f"{rep[key]['q']:.4%}",
                         "Calls inside tolerance": f"{e['call']['n_ok']} of 9",
                         "Largest call error": f"{e['call']['max_rel']:.3%}",
                         "Largest delta error": f"{e['delta']['max_abs']:.4f}",
                         "Largest vega-ratio error": f"{e['vega_ratio']['max_abs']:.4f}",
                         "Largest bound error": f"{max(e['lower']['max_abs'], e['upper']['max_abs']):.4f}",
                         "Largest Pi error": f"{e['Pi']['max_abs']:.4f}"})
    t["rep_errors"] = {"columns": list(err_rows[0]), "rows": err_rows}
    rows = []
    for spec in ("registered", "screened"):
        for e, v in app[spec].items():
            rows.append({"Version": spec, "Expiry": e, "Days": str(v["days"]), "Quotes": str(v["n_quotes"]),
                         "Forward": f"{v['F']:.2f}", "r": f"{v['r']:.2%}", "q": f"{v['q']:.2%}",
                         "ATM vol": f"{v['atm_iv']:.1%}", "RN vol": f"{v['rn_vol']:.1%}", "Skew": f"{v['skew']:.2f}",
                         "Excess kurtosis": f"{v['exkurt']:.1f}", "Knots": str(v["n_knots"]), "Negative mass": f"{max(v['neg_mass'], 0.0):.2%}",
                         "Pi in bounds": f"{v['bounds_share']:.0%}", "Holdout in spread": f"{v['holdout_share']:.0%}",
                         "P(fall 20%)": f"{v['tail_prob']:.2%}"})
    t["application"] = {"columns": list(rows[0]), "rows": rows}
    rows = []
    for e, v in app["screened"].items():
        rows.append({"Expiry": e, "Days": str(v["days"]),
                     **{f"Step {k}": f"{max(s['neg_mass'], 0.0):.2%}" for k, s in v["scan"].items()},
                     "Smallest clean step": "none" if v["smallest_nonneg_step"] is None else str(v["smallest_nonneg_step"])})
    t["step_scan"] = {"columns": list(rows[0]), "rows": rows}
    t["spy_table1"] = {"columns": ["X", "Strike", "Strike / spot", "Vol", "Call value", "Delta", "Vega / ATM vega",
                                   "Lower bound", "Upper bound", "Pi(X)", "Inside"],
                       "rows": [{"X": f"{r.X:.3f}", "Strike": f"{r.strike:.0f}", "Strike / spot": f"{r.x_actual:.3f}",
                                 "Vol": f"{r.vol:.2f}", "Call value": f"{r.call:.2f}", "Delta": f"{r.delta:.4f}",
                                 "Vega / ATM vega": f"{r.vega_ratio:.4f}", "Lower bound": f"{r.lower:.4f}",
                                 "Upper bound": f"{r.upper:.4f}", "Pi(X)": f"{r.Pi:.4f}",
                                 "Inside": "yes" if r.in_bounds else "no"} for r in spy_t1.itertuples()]}
    rows = [{"Expiry": e, "Days": str(v["days"]), "Risk-neutral": f"{v['tail_prob']:.2%}",
             "Historical": f"{hist[e]['freq']:.2%}", "Ratio": f"{v['tail_prob'] / hist[e]['freq']:.1f}",
             "1st percentile return": f"{-v['var99']:.1%}",
             "RN vol": f"{v['rn_vol']:.1%}", "Realized vol (1y)": f"{rv:.1%}"} for e, v in app["screened"].items()]
    t["tail"] = {"columns": list(rows[0]), "rows": rows}
    c = cfg["claims"]
    tol = cfg["replication"]["tol"]
    fmt = {**c, "d": tol["delta"], "v": tol["vega_ratio"], "b": tol["bounds"], "p": tol["pi"]}
    t["claims"] = {"columns": ["Claim", "Result"],
                   "rows": [{"Claim": CLAIM_TEXT[k].format(**fmt), "Result": "holds" if v else "fails"} for k, v in cl.items()]}
    return t


def main() -> None:
    t0 = time.time()
    cfg, tg = load_config(), load_targets()
    rep = replicate.run(cfg, tg)

    q, meta = data.chain(cfg)
    asof, spot = meta["asof"], float(meta["spot"])
    px = data.history(cfg, asof)
    rates = data.tbills(cfg, asof)
    rv = apply.realized_vol(px)
    syn = apply.synthetic(cfg)
    full = {"registered": {}, "screened": {}}
    app = {"registered": {}, "screened": {}}
    hist = {}
    for e in meta["expiries"]:
        days = _days(e, asof)
        r_tb = data.rate_for(rates, days)
        for spec in ("registered", "screened"):
            r = apply.one_expiry(q, e, asof, spot, cfg, r_tb, screened=(spec == "screened"))
            full[spec][e] = r
            app[spec][e] = summarise_expiry(r)
        hist[e] = apply.historical_tail(px, days, cfg["application"]["tail_shock"])
    # the screen settings I tried before settling on the one in config.yaml (post hoc, recorded so the choice is visible)
    sweep = []
    sw, base = cfg["post_hoc"]["screen_sweep"], dict(cfg["post_hoc"]["iv_screen"])
    for deg in sw["deg"]:
        for fl in sw["floor"]:
            c2 = {**cfg, "post_hoc": {**cfg["post_hoc"], "iv_screen": {**base, "deg": deg, "floor": fl}}}
            row = {"Fit": "line" if deg == 1 else "quadratic", "Floor": f"{fl:.3f}",
                   "Chosen": "yes" if (deg, fl) == (base["deg"], base["floor"]) else ""}
            for e in meta["expiries"]:
                r = apply.one_expiry(q, e, asof, spot, c2, data.rate_for(rates, _days(e, asof)), screened=True)
                row[f"{_days(e, asof)}d dropped / holdout"] = f"{r['n_dropped']} / {r['holdout']['share_inside']:.0%}"
            sweep.append(row)
    X = [row["X"] for row in tg["table1"]["rows"]["07Aug2008"]]
    e91 = min(app["screened"], key=lambda e: abs(app["screened"][e]["days"] - cfg["post_hoc"]["table1_expiry_days"]))
    spy_t1 = apply.spy_table1(full["screened"][e91], X, cfg["method"]["delta_step"])
    spy_t1["x_actual"] = spy_t1["strike"] / spot

    # does the tenor implied by the footnote forward close the 2008 call gap? (it does not)
    t1 = tg["table1"]
    alt = replicate.one_date(t1["rows"]["07Aug2008"], t1["inputs"]["07Aug2008"], rep["07Aug2008"]["implied_tau"],
                             cfg["method"]["delta_step"])
    rep08_tau_err = replicate.compare(alt, cfg["replication"]["tol"])["call"]["max_rel"]
    cl = claims(rep, app, hist, rv, syn, cfg)
    ph = {
        "rep_2008_fitted_all_ok": all(rep["07Aug2008_fitted"]["errors"][c]["all_ok"] for c in COLS),
        "screen_holdout_all": all(v["holdout_share"] >= cfg["claims"]["holdout_share_min"] for v in app["screened"].values()),
        "spy_table1_in_bounds": int(spy_t1["in_bounds"].sum()),
        "spy_table1_n": int(len(spy_t1)),
    }
    reg, scr = app["registered"], app["screened"]
    exps = meta["expiries"]
    rep08, rep08f, rep14 = rep["07Aug2008"], rep["07Aug2008_fitted"], rep["04Apr2014"]
    results = {
        "generated": dt.date.today().isoformat(),
        "snapshot": {"asof": asof, "spot": spot, "expiries": exps, "n_raw_quotes": int(len(q)),
                     "rates": {str(k): v for k, v in rates.items()}, "history_first": str(px.index[0].date()),
                     "history_last": str(px.index[-1].date()), "history_n": int(len(px))},
        "replication": {k: {"S": v["S"], "r": v["r"], "q": v["q"], "F": v["F"], "inferred": v["inferred"],
                            "implied_tau": v.get("implied_tau"), "errors": v.get("errors"),
                            "mine": v["mine"].to_dict(orient="list")} for k, v in rep.items()},
        "application": app, "historical_tail": hist, "realized_vol": rv,
        "synthetic": {k: v for k, v in syn.items() if k not in ("K", "pdf", "true")},
        "spy_table1": spy_t1.to_dict(orient="list"),
        "claims": cl, "post_hoc": ph,
        "prose": {
            "claims_held": sum(cl.values()), "claims_total": len(cl), "runtime_s": round(time.time() - t0, 1),
            "e91": e91, "e91_days": scr[e91]["days"],
            "rep08_q_fit": rep08f["q"], "rep08_r_fit": rep08f["r"], "rep08_q_gap": rep08["q"] - rep08f["q"],
            "rep08_call_max_rel": rep08["errors"]["call"]["max_rel"], "rep08f_call_max_rel": rep08f["errors"]["call"]["max_rel"],
            "rep08_calls_ok": rep08["errors"]["call"]["n_ok"], "rep08_deltas_ok": rep08["errors"]["delta"]["n_ok"],
            "rep08f_pi_max": rep08f["errors"]["Pi"]["max_abs"], "rep08_pi_max": rep08["errors"]["Pi"]["max_abs"],
            "rep14_r": rep14["r"], "rep14_q": rep14["q"], "rep14_call_max_rel": rep14["errors"]["call"]["max_rel"],
            "rep14_pi_max": rep14["errors"]["Pi"]["max_abs"], "rep14_fit_resid": rep14["inferred"]["max_rel_resid"],
            "rep08_tau_implied": rep08["implied_tau"], "rep08_F_mine": rep08["F"],
            "reg_DF_max": max(v["parity"]["DF"] for v in reg.values()),
            "reg_r_min": min(-np.log(v["parity"]["DF"]) / v["tau"] for v in reg.values()),
            "all_reg_DF_above_1": all(v["parity"]["DF"] > 1 for v in reg.values()),
            "r_tb_min": min(v["r"] for v in scr.values()), "r_tb_max": max(v["r"] for v in scr.values()),
            "dropped_min": min(v["n_dropped"] for v in scr.values()), "dropped_max": max(v["n_dropped"] for v in scr.values()),
            "reg_neg_max": max(v["neg_mass"] for v in reg.values()), "scr_neg_max": max(v["neg_mass"] for v in scr.values()),
            "reg_neg_182": reg[exps[-1]]["neg_mass"], "scr_neg_182": scr[exps[-1]]["neg_mass"],
            "reg_hold_182": reg[exps[-1]]["holdout_share"], "scr_hold_182": scr[exps[-1]]["holdout_share"],
            "reg_hold_min": min(v["holdout_share"] for v in reg.values()), "scr_hold_min": min(v["holdout_share"] for v in scr.values()),
            "reg_bounds_max": max(v["bounds_share"] for v in reg.values()), "reg_bounds_min": min(v["bounds_share"] for v in reg.values()),
            "reg_bounds_unc_max": max(v["bounds_share_uncrossed"] for v in reg.values()),
            "reg_crossed_min": min(v["bounds_crossed"] for v in reg.values()), "reg_crossed_max": max(v["bounds_crossed"] for v in reg.values()),
            "skew_min": min(v["skew"] for v in scr.values()), "skew_max": max(v["skew"] for v in scr.values()),
            "rn_vol_min": min(v["rn_vol"] for v in scr.values()), "rn_vol_max": max(v["rn_vol"] for v in scr.values()),
            "atm_min": min(v["atm_iv"] for v in scr.values()), "atm_max": max(v["atm_iv"] for v in scr.values()),
            "days_str": ", ".join(str(scr[e]["days"]) for e in exps[:-1]) + " and " + str(scr[exps[-1]]["days"]),
            "mode_above_F_all": all(v["mode_over_F"] > 0 for v in scr.values()),
            "mode_over_F_min": min(v["mode_over_F"] for v in scr.values()),
            "mode_over_F_max": max(v["mode_over_F"] for v in scr.values()),
            "rep08_tau_call_err": rep08_tau_err,
            "s30": {k: v for k, v in scr[exps[0]].items() if k != "scan"},
            "s91": {k: v for k, v in scr[e91].items() if k != "scan"},
            "r91": {k: v for k, v in reg[e91].items() if k != "scan"},
            "s182": {k: v for k, v in scr[exps[-1]].items() if k != "scan"},
            "r182": {k: v for k, v in reg[exps[-1]].items() if k != "scan"},
            "h91": hist[e91], "h182": hist[exps[-1]],
            "var99_91": scr[e91]["var99"], "tail91": scr[e91]["tail_prob"], "hist91": hist[e91]["freq"], "tail91_ratio": scr[e91]["tail_prob"] / hist[e91]["freq"],
            "tail_ratio_min": min(scr[e]["tail_prob"] / hist[e]["freq"] for e in exps),
            "tail_ratio_max": max(scr[e]["tail_prob"] / hist[e]["freq"] for e in exps),
            "nonneg_steps": sorted({str(v["smallest_nonneg_step"]) for v in scr.values()}),
            "x_min_min": min(v["x_min"] for v in scr.values()), "x_max_max": max(v["x_max"] for v in scr.values()),
            "spy_t1_x_top": float(spy_t1["x_actual"].iloc[-1]),
            "e91_neg_reg": reg[e91]["neg_mass"], "e91_neg_scr": scr[e91]["neg_mass"],
            "syn_err": syn["max_err_rel_peak"], "syn_vol": syn["rn_vol"],
            "scr_bounds_min": min(v["bounds_share"] for v in scr.values()),
            "scr_bounds_max": max(v["bounds_share"] for v in scr.values()),
            "knots_min": min(v["n_knots"] for v in scr.values()), "knots_max": max(v["n_knots"] for v in scr.values()),
            "quotes_min": min(v["n_quotes"] for v in reg.values()), "quotes_max": max(v["n_quotes"] for v in reg.values()),
            "rv": rv, "rn_minus_atm_min": min(v["rn_vol"] - v["atm_iv"] for v in scr.values()),
            "rep14_S": rep14["S"], "rep08_F_paper": tg["table1"]["inputs"]["07Aug2008"]["F"],
            "rep08_F_fit": rep08f["F"],
        },
    }
    # a coarse copy of the 3-month density and its lognormal, for the portfolio card's thumbnail
    d = full["screened"][e91]["density"]
    ret = d["K"] / spot - 1
    sel = (ret >= -0.40) & (ret <= 0.25)
    idx = np.flatnonzero(sel)[::12]
    r91 = full["screened"][e91]
    sd = r91["atm_iv"] * np.sqrt(r91["tau"])
    from scipy.stats import norm
    ln = norm.pdf(np.log(d["K"][idx] / r91["F"]), -0.5 * sd ** 2, sd) / d["K"][idx]
    results["thumb"] = {"ret": ret[idx].round(4).tolist(), "pdf": (d["pdf"][idx] * spot / 100).round(5).tolist(),
                        "lognormal": (ln * spot / 100).round(5).tolist()}
    results["tables"] = tables(rep, app, spy_t1, hist, rv, cl, cfg, tg)
    results["tables"]["screen_sweep"] = {"columns": list(sweep[0]), "rows": sweep}
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "results.json").write_text(json.dumps(results, indent=1, default=_r), encoding="utf-8")
    # the quotes behind every SPY number, so a fresh clone reruns without downloading the chain again
    if not (REPORTS / "spy_chain_snapshot.csv.gz").exists():   # written once: gzip stamps the time, so rewriting churns git
        q.to_csv(REPORTS / "spy_chain_snapshot.csv.gz", index=False)
        pd.Series(meta).to_json(REPORTS / "spy_chain_snapshot.json")
    from . import figures
    figures.make_all(results, rep, full, syn, hist, cfg, tg)
    print(json.dumps(cl, indent=1))
    print(json.dumps(ph, indent=1))
    print(f"done in {results['prose']['runtime_s']} s")


if __name__ == "__main__":
    main()
