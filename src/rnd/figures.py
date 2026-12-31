"""The eight figures, written to figures/ and copied to docs/figures/ for the project page."""
from __future__ import annotations

import shutil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import norm  # noqa: E402

from . import malz  # noqa: E402
from . import vizstyle as V  # noqa: E402
from .config import ROOT  # noqa: E402

FIG = ROOT / "figures"
DATE_LABEL = {"07Aug2008": "7 Aug 2008", "04Apr2014": "4 Apr 2014", "21Dec2012": "21 Dec 2012"}


def _style():
    V.apply()
    matplotlib.rcParams["axes.axisbelow"] = True


def _save(fig, name):
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / name)
    plt.close(fig)


def _paper_curve(res: dict, tau: float, step: float, xs: np.ndarray):
    p = res["paper"]
    S, r, q = res["S"], res["r"], res["q"]
    smile = malz.clamped_smile(p["X"].to_numpy(), p["vol"].to_numpy() / 100)
    fn = lambda k: malz.bs_call(S, k, tau, smile(np.asarray(k) / S), r, q)  # noqa: E731
    F = S * np.exp((r - q) * tau)
    K = S * xs
    return fn, malz.cdf(fn, K, step * F, r, tau), malz.pdf(fn, K, step * F, r, tau), smile


def table1(rep: dict, cfg: dict):
    """Fig 1: Malz's Table 1 as a picture: model-free bounds, his Pi(X) and mine."""
    _style()
    tau, step = cfg["replication"]["tenor"], cfg["method"]["delta_step"]
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9), sharey=True)
    for ax, d in zip(axes, cfg["replication"]["dates"]):
        res = rep[d]
        p, m = res["paper"], res["mine"]
        xs = np.linspace(0.75, 1.25, 400)
        _, cdf, _, _ = _paper_curve(res, tau, step, xs)
        ax.plot(xs, cdf, color=V.SERIES[0], lw=1.6, label="my spline Pi(X)")
        for i in range(len(p)):
            ax.plot([p["X"].iloc[i]] * 2, [p["lower"].iloc[i], p["upper"].iloc[i]], color=V.NEUTRAL, lw=5,
                    solid_capstyle="round", alpha=0.55, label="model-free bounds (paper)" if i == 0 else None)
        ax.plot(p["X"], p["Pi"], "o", ms=8, mfc="none", mec=V.INK, mew=1.4, label="Pi(X), paper")
        ax.plot(m["X"], m["Pi"], "x", ms=7, color=V.SERIES[1], mew=2, label="Pi(X), mine")
        ax.set_title(f"S&P 500, {DATE_LABEL[d]}, 3-month options", fontsize=10)
        ax.set_xlabel("exercise price / spot")
        ax.set_xlim(0.75, 1.25)
    axes[0].set_ylabel("risk-neutral probability index ends below X")
    axes[0].legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    _save(fig, "fig1_table1.png")


def figure2(rep: dict, cfg: dict):
    """Fig 2: the 21 Dec 2012 smile printed on p.13 run through the method, as in Malz's Figure 2."""
    _style()
    res = rep["21Dec2012"]
    tau, step = cfg["replication"]["tenor"], cfg["method"]["delta_step"]
    xs = np.linspace(0.55, 1.45, 1200)
    _, cdf, pdf, smile = _paper_curve(res, tau, step, xs)
    p = res["paper"]
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.5))
    ax = axes[0]
    ax.plot(xs, smile(xs) * 100, color=V.SERIES[0], lw=2, label="clamped spline, flat beyond the data")
    ax.plot(p["X"], p["vol"], "o", ms=6, color=V.INK, label="Bloomberg smile, p.13")
    ax.set_title("Smile", fontsize=10)
    ax.set_xlabel("exercise price / spot")
    ax.set_ylabel("implied volatility, %")
    ax.legend(fontsize=7.8, loc="lower left")
    K = res["S"] * xs
    axes[1].plot(K, cdf, color=V.SERIES[0])
    axes[1].set_title("Risk-neutral distribution Pi(X)", fontsize=10)
    axes[2].plot(K, pdf, color=V.SERIES[0])
    axes[2].set_title("Risk-neutral density pi(X)", fontsize=10)
    for a in axes[1:]:
        a.set_xlabel("S&P 500 level in 3 months")
        a.axvline(res["F"], color=V.NEUTRAL, lw=0.8, ls=":")
    axes[2].text(res["F"], axes[2].get_ylim()[1] * 0.96, " forward", fontsize=8, color=V.INK_2, va="top")
    fig.tight_layout()
    _save(fig, "fig2_malz_figure2.png")


def smiles(full: dict, res: dict):
    """Fig 3: SPY smiles per expiry after the screen; dropped quotes in grey."""
    _style()
    spot = res["snapshot"]["spot"]
    exps = list(full["screened"])
    cols = V.ramp(len(exps))
    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    for e, c in zip(exps, cols):
        r = full["screened"][e]
        s, dr = r["smile"], r["dropped"]
        x = (s["strike"] / spot).to_numpy()
        xs = np.linspace(x.min(), x.max(), 600)
        kn = r["knots"]
        xk = (kn["strike"] / spot).to_numpy()
        ax.plot(x, s["iv"] * 100, ".", ms=2.2, color=c, alpha=0.6)
        ax.plot(xs, malz.clamped_smile(xk, kn["iv"])(xs) * 100, color=c, lw=1.6, label=f"{e} ({r['days']} days)")
        ax.plot(xk, kn["iv"] * 100, "o", ms=4, color=c, mec=V.SURFACE, mew=0.8)
        if len(dr):
            ax.plot(dr["strike"] / spot, dr["iv"] * 100, "x", ms=4, color=V.CRITICAL, mew=1,
                    label="screened out" if e == exps[0] else None)
    ax.axvline(1, color=V.NEUTRAL, lw=0.8, ls=":")
    ax.set_xlabel("strike / spot")
    ax.set_ylabel("Black implied volatility, %")
    ax.set_title(f"SPY out-of-the-money implied volatility, close of {res['snapshot']['asof']} "
                 f"(dots: quotes, circles: spline knots)", fontsize=10)
    ax.legend(fontsize=8, loc="upper right")
    _save(fig, "fig3_spy_smiles.png")


def densities(full: dict, res: dict):
    """Fig 4: risk-neutral densities of the SPY return to each expiry, with a lognormal at the 91-day ATM vol."""
    _style()
    spot = res["snapshot"]["spot"]
    exps = list(full["screened"])
    cols = V.ramp(len(exps))
    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    for e, c in zip(exps, cols):
        d = full["screened"][e]["density"]
        ret = (d["K"] / spot - 1) * 100
        ax.plot(ret, d["pdf"] * spot / 100, color=c, lw=1.8, label=f"{e} ({full['screened'][e]['days']} days)")
    e91 = res["prose"]["e91"]
    r = full["screened"][e91]
    K = r["density"]["K"]
    sd = r["atm_iv"] * np.sqrt(r["tau"])
    ln = norm.pdf(np.log(K / r["F"]), -0.5 * sd ** 2, sd) / K
    ax.plot((K / spot - 1) * 100, ln * spot / 100, color=V.INK_2, lw=1.2, ls="--",
            label=f"lognormal at the {r['days']}-day ATM vol")
    ax.axhline(0, color=V.INK_2, lw=0.6)
    ax.set_xlim(-40, 25)
    ax.set_xlabel("SPY price change to expiry, %")
    ax.set_ylabel("probability per 1% move")
    ax.set_title("Risk-neutral densities from the SPY chain (post hoc knots, step 0.025 F)", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    _save(fig, "fig4_spy_densities.png")


def step_and_screen(full: dict, res: dict, cfg: dict):
    """Fig 5: left, the 91-day density for each finite-difference step; right, the 182-day density before and after
    the stale-quote screen."""
    _style()
    spot = res["snapshot"]["spot"]
    e91 = res["prose"]["e91"]
    exps = list(full["screened"])
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 3.9))
    ax = axes[0]
    r = full["screened"][e91]
    grid = np.linspace(cfg["method"]["grid_lo"], cfg["method"]["grid_hi"], cfg["method"]["grid_n"])
    steps = cfg["method"]["delta_grid"]
    for st, c in zip(steps, V.ramp(len(steps))):
        from .apply import density
        d = density(r["call_fn"], r["F"], r["DF"], r["tau"], st * r["F"], grid)
        ax.plot((d["K"] / spot - 1) * 100, d["pdf"] * spot / 100, color=c, lw=1.5, label=f"step {st} F")
    ax.axhline(0, color=V.INK_2, lw=0.6)
    ax.set_xlim(-35, 20)
    ax.set_title(f"{e91}: finite-difference step", fontsize=10)
    ax.set_xlabel("SPY price change to expiry, %")
    ax.set_ylabel("probability per 1% move")
    ax.legend(fontsize=7.8, loc="upper left")
    ax = axes[1]
    e = exps[-1]
    for spec, c, lab in (("registered", V.SERIES[1], "every quote (registered)"),
                         ("screened", V.SERIES[0], "screened, one knot per 2.5% (post hoc)")):
        d = full[spec][e]["density"]
        ax.plot((d["K"] / spot - 1) * 100, d["pdf"] * spot / 100, color=c, lw=1.5, label=lab)
    ax.axhline(0, color=V.INK_2, lw=0.6)
    ax.set_xlim(-35, 25)
    ax.set_title(f"{e}: every quote as a knot against the post hoc knots", fontsize=10)
    ax.set_xlabel("SPY price change to expiry, %")
    ax.legend(fontsize=7.8, loc="upper left")
    fig.tight_layout()
    _save(fig, "fig5_step_and_screen.png")


def tail(res: dict):
    """Fig 6: risk-neutral chance of a 20% fall against its historical frequency, per expiry."""
    _style()
    app, hist = res["application"]["screened"], res["historical_tail"]
    exps = list(app)
    x = np.arange(len(exps))
    rn = [app[e]["tail_prob"] * 100 for e in exps]
    hi = [hist[e]["freq"] * 100 for e in exps]
    fig, ax = plt.subplots(figsize=(8.0, 3.8))
    w = 0.36
    b1 = ax.bar(x - w / 2 - 0.01, rn, w, color=V.SERIES[0], label="risk-neutral, from options")
    b2 = ax.bar(x + w / 2 + 0.01, hi, w, color=V.SERIES[1],
                label=f"historical frequency, {res['snapshot']['history_first'][:4]}-{res['snapshot']['history_last'][:4]}")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{b.get_height():.2f}%", ha="center",
                    va="bottom", fontsize=8, color=V.INK)
    ax.set_xticks(x, [f"{app[e]['days']} days" for e in exps])
    ax.set_ylabel("chance SPY ends 20% or more lower, %")
    ax.set_title("Option-implied crash probability against SPY's own history", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    _save(fig, "fig6_tail.png")


def holdout(full: dict):
    """Fig 7: held-out quotes repriced by the spline fitted on the other half, in units of half the bid-ask spread."""
    _style()
    exps = list(full["screened"])
    fig, ax = plt.subplots(figsize=(8.4, 3.8))
    ax.axhspan(-1, 1, color=V.GRID, alpha=0.7, lw=0, label="inside the bid-ask spread")
    for e, c in zip(exps, V.ramp(len(exps))):
        h = full["screened"][e]["holdout"]
        ax.plot(h["x"], h["err_halfspreads"], "o", ms=3.5, color=c, label=f"{e} ({full['screened'][e]['days']} days)")
    ax.set_ylim(-3, 3)
    ax.set_xlabel("strike / spot")
    ax.set_ylabel("(model - mid) / half spread")
    ax.set_title("Repricing quotes the spline never saw", fontsize=10)
    ax.legend(fontsize=7.8, loc="lower left", ncol=2)
    _save(fig, "fig7_holdout.png")


def synthetic(syn: dict, cfg: dict):
    """Fig 8: a flat 20% smile must give back the lognormal density."""
    _style()
    sy = cfg["application"]["synthetic"]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.plot(syn["K"], syn["true"], color=V.INK_2, lw=3, alpha=0.5, label="lognormal, sigma 20%")
    ax.plot(syn["K"], syn["pdf"], color=V.SERIES[0], lw=1.4, ls="--", label="method, step 0.025 F")
    ax.set_xlim(sy["F"] * 0.5, sy["F"] * 1.6)
    ax.set_xlabel("price at expiry")
    ax.set_ylabel("density")
    ax.set_title(f"Flat-smile check: largest gap {syn['max_err_rel_peak']:.2%} of the peak", fontsize=10)
    ax.legend(fontsize=8)
    _save(fig, "fig8_synthetic.png")


def make_all(res: dict, rep: dict, full: dict, syn: dict, hist: dict, cfg: dict, targets: dict):
    table1(rep, cfg)
    figure2(rep, cfg)
    smiles(full, res)
    densities(full, res)
    step_and_screen(full, res, cfg)
    tail(res)
    holdout(full)
    synthetic(syn, cfg)
    docs = ROOT / "docs" / "figures"
    docs.mkdir(parents=True, exist_ok=True)
    for f in FIG.glob("fig*.png"):
        shutil.copy(f, docs / f.name)
