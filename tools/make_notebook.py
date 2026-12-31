"""Write notebooks/Risk_Neutral_Density_Replication.ipynb (executed afterwards with nbconvert).

The data profile, the parity forward and Table 1 are computed live in the notebook. The full analysis is read from
reports/, written by `python -m rnd.run_all`. Numbers in the prose are {{tokens}} filled from reports/results.json,
paper/targets.json and config.yaml by tools/render.py.

    python tools/make_notebook.py           write the notebook
    python tools/make_notebook.py --check   exit 1 if the notebook's text is out of date (used by the tests)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from render import load_context, render_text  # noqa: E402

OUT = ROOT / "notebooks" / "Risk_Neutral_Density_Replication.ipynb"

CELLS = [
("md", """# What do option prices say the market expects? Replicating Malz (2014) on the risk-neutral density

Replication of Malz, A. M. (2014), "A Simple and Reliable Way to Compute Option-Based Risk-Neutral Distributions",
Federal Reserve Bank of New York Staff Reports no. 677, which turns the Breeden and Litzenberger (1978) result into a
recipe for real option quotes. An independent project for my portfolio; the idea came from a post of quant project
ideas that listed recovering the risk-neutral density from option prices.

Short version. Breeden and Litzenberger showed that the second derivative of the call price with respect to the
strike is the discounted probability density the market is pricing for the future price. Malz's recipe gets that
derivative from a handful of implied volatilities: fit a clamped cubic spline to the smile, price calls with
Black-Scholes at the fitted vols, and take finite differences. I rebuilt his Table 1 cell by cell, ran his
21 December 2012 smile through the recipe, and then used it on the SPY option chain at the close of
{{results.snapshot.asof}} for four expiries from {{results.prose.s30.days}} to {{results.prose.s182.days}} days.

Main results. The 2014 block of Table 1 comes back to within {{results.prose.rep14_call_max_rel:.3%}} on every call. The
2008 block misses by up to {{results.prose.rep08_call_max_rel:.1%}} with the printed rates and matches once the dividend
yield is fitted, at {{results.prose.rep08_q_fit:.2%}} instead of the printed {{targets.table1.inputs.07Aug2008.q:.4%}}. On
SPY, the 3-month density puts a {{results.prose.tail91:.1%}} chance on a fall of 20% or more, about
{{results.prose.tail91_ratio:.0f}} times how often SPY has fallen that much over 3 months since
{{results.snapshot.history_first:.4}}. Raw quotes needed three fixes I had not planned (T-bill discounting, a stale-quote
screen, wider knot spacing), and all three are reported next to the registered version.
{{results.prose.claims_held}} of my {{results.prose.claims_total}} pre-registered claims hold; section 10 goes through the
ones that do not."""),

("md", """## 0. Setup

The package `rnd` in `src/` holds the code. `config.yaml` holds every setting and was committed before any option
data was downloaded, with a `post_hoc` block added after the first run. `paper/targets.json` holds the numbers I
took from the paper with page references, and `reports/results.json` what the run produced. The option snapshot is
committed in `reports/` so the run can be repeated; prices and T-bill yields are downloaded on first use."""),

("code", """import json, sys
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
import numpy as np, pandas as pd
from IPython.display import Image, display
from rnd import apply, data, replicate
from rnd.config import load_config, load_targets
cfg, tg = load_config(), load_targets()
res = json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf-8"))
tab = lambda name: pd.DataFrame(res["tables"][name]["rows"])
fig = lambda name: display(Image(str(ROOT / "figures" / name)))
pd.set_option("display.width", 220, "display.max_columns", 20)"""),

("md", """## 1. The paper in one page

A European call pays max(S_T - X, 0). Its price is the discounted risk-neutral expectation of that payoff, so
differentiating twice with respect to the exercise price X gives Breeden and Litzenberger's result (Malz eqs. 1 to 3):
the first derivative gives the cumulative probability Pi(X) = 1 + e^{r tau} dc/dX, and the second gives the density
pi(X) = e^{r tau} d2c/dX2. The catch is that quotes exist at a few strikes only, and differentiating noisy prices
twice is unstable. Malz's recipe:

```
input: implied vols at a few moneyness levels X / S (Bloomberg smile), spot S, rate r, dividend yield q, tenor tau
smile(x) = clamped cubic spline through the points, slope zero at both ends, flat beyond them   # Sect. 2.3
c(X) = BlackScholes(S, X, tau, smile(X / S), r, q)                                                # eq. 4
Pi(X) ~ 1 + e^{r tau} [c(X + D/2) - c(X - D/2)] / D                                                # Sect. 2.2
pi(X) ~ e^{r tau} [c(X + D) + c(X - D) - 2 c(X)] / D^2,   D = 0.025 x forward                     # p.13
diagnostics (Table 1): call value, delta, vega / ATM vega, model-free bounds on Pi from successive
                       call differences, and the spline-based Pi, at nine exercise prices
tail risk: probability of a 20% fall in 3 months, and the first percentile of the return            # p.15
```

The clamp matters most. Flat extrapolation means the vols of very deep out-of-the-money options equal the vol
at the last quoted strike, and clamping makes the spline arrive there with zero slope, so the call function stays
smooth and the tails of the density are lognormal beyond the data.

Paper against this replication:

| | Paper | This replication |
|---|---|---|
| Data | Bloomberg 3-month SPX smiles, nine moneyness levels | Table 1 inputs from the paper; for the application, every SPY quote at the close of {{results.snapshot.asof}} from yfinance |
| Rates | 3-month T-bill and trailing 12-month dividend yield (p.13) | Table 1: footnote rates for 2008, fitted to the calls for 2014; SPY: FRED T-bill yields and the parity forward |
| Tenor | 3 months | 0.25 years for Table 1; {{results.prose.days_str}} days for SPY |
| Spline | Clamped cubic, flat extrapolation | Same (scipy CubicSpline with zero end slopes) |
| Step D | 0.025 of the forward, chosen so the density stays positive | 0.025 of the forward, and a scan over {{config.method.delta_grid}} |
| Output | Table 1, Figure 2, tail-risk time series since 2005 | Table 1, Figure 2, a one-day SPY cross-section across four expiries; no time series |

Design choices that are mine, with the reason:

| Choice | What I did | Why |
|---|---|---|
| 2014 rates | r and q by least squares on the nine printed calls | The footnote's inputs belong to 21 Dec 2012, not to the 2014 block (paper/targets.json notes) |
| SPY quotes | Out-of-the-money only: puts below the forward, calls above | They carry the information and the least early-exercise value; SPY options are American |
| Quote filter | Bid at least {{config.application.min_bid}}, spread at most {{config.application.max_rel_spread:.0%}} of mid | Zero bids and very wide quotes are not prices |
| Implied vol | Black on the forward with the T-bill discount factor | Puts and calls then share one forward, as put-call parity requires |
| Holdout | Registered: fit on every other strike, price the rest. Post hoc: price every quote that is not a knot | A density is only as good as the prices it reproduces |
| History | Overlapping windows of the same calendar length since {{config.application.history_start}}, price returns | The options pay on the price, not on total return |
| Realized vol | Last 252 daily log returns of the dividend-adjusted close | The usual one-year measure |"""),

("md", """## 2. The data

Two sources. For the replication, the paper itself: Table 1 (printed p.27) was transcribed into
`paper/targets.json` by a script reading the PDF text, along with the footnote inputs and the p.13 smile. For the
application, the yfinance SPY chain for the four expiries nearest {{config.application.target_days}} days, cached when
first downloaded. The cell below profiles the snapshot: how many quotes came down and how many survive the filter."""),

("code", """q, meta = data.chain(cfg)
print({k: meta[k] for k in ("asof", "spot", "expiries")})
q["mid"] = (q["bid"] + q["ask"]) / 2
kept = apply.clean(q, cfg["application"])
prof = pd.DataFrame({"quotes": q.groupby(["expiry", "type"]).size(),
                     "after filter": kept.groupby(["expiry", "type"]).size(),
                     "median spread / mid": ((kept["ask"] - kept["bid"]) / kept["mid"]).groupby([kept["expiry"], kept["type"]]).median().round(3)})
prof"""),

("md", """The snapshot has {{results.snapshot.n_raw_quotes}} quotes with SPY at {{results.snapshot.spot:.2f}}. Strikes are as
little as $1 apart near the money and wider in the wings, so each expiry has far more points than the nine Malz
worked with.
Quotes are end of day: the session ran before the 31 December open, so they are the 30 December closing quotes. A
quote can still be stale, meaning a bid and ask left over from earlier that nobody updated, and section 5 shows
that this matters."""),

("md", """## 3. Table 1, cell by cell

For each date I take the nine exercise prices and vols, price the calls with Black-Scholes, and compute the delta,
the vega relative to the at-the-money vega, the model-free bounds on Pi from successive call differences (p.12), and
the spline-based Pi with D = 0.025 of the forward. The cell recomputes everything and prints the largest error in
each column."""),

("code", """rep = replicate.run(cfg, tg)
pd.DataFrame({k: {c: v["max_abs"] for c, v in rep[k]["errors"].items() if isinstance(v, dict)}
              for k in ("07Aug2008", "07Aug2008_fitted", "04Apr2014")}).T.round(5)"""),

("code", """fig("fig1_table1.png")
tab("rep_errors")"""),

("md", """The 4 April 2014 block matches. With r = {{results.prose.rep14_r:.4%}} and q = {{results.prose.rep14_q:.4%}} fitted to
its own calls (the fit leaves a largest relative residual of {{results.prose.rep14_fit_resid:.1e}}), every call is within
{{results.prose.rep14_call_max_rel:.3%}}, the largest delta, vega-ratio and bound errors are
{{results.replication.04Apr2014.errors.delta.max_abs:.1e}}, {{results.replication.04Apr2014.errors.vega_ratio.max_abs:.1e}} and
{{results.replication.04Apr2014.errors.lower.max_abs:.1e}}, and the spline Pi is within {{results.prose.rep14_pi_max:.4f}}.

The 7 August 2008 block does not, with the inputs the footnote prints (S = {{targets.table1.inputs.07Aug2008.S}},
r = {{targets.table1.inputs.07Aug2008.r:.3%}}, q = {{targets.table1.inputs.07Aug2008.q:.4%}}). Only
{{results.prose.rep08_calls_ok}} of the 9 calls are within my 0.5% tolerance and the largest miss is
{{results.prose.rep08_call_max_rel:.2%}}; only {{results.prose.rep08_deltas_ok}} deltas are within 0.001. The Pi column
still passes, because Pi depends mostly on the shape of the smile and little on the rate level. Fitting r and q to the
2008 calls, as I did for 2014, gives r = {{results.prose.rep08_r_fit:.4%}} and q = {{results.prose.rep08_q_fit:.4%}}, and
then every cell is inside tolerance. So the 2008 table looks computed with a dividend yield about
{{results.prose.rep08_q_gap:.2%}} lower than the one printed. The footnote's forward of
{{targets.table1.inputs.07Aug2008.F}} agrees with the printed yield, not the fitted one (with the printed inputs and a
0.25-year tenor I get {{results.prose.rep08_F_mine:.2f}}; with the fitted yield {{results.prose.rep08_F_fit:.2f}}), so the
footnote and the table disagree with each other. The tenor implied by that forward is
{{results.prose.rep08_tau_implied:.4f}} years, a little under the 0.25 I used. Using that tenor instead makes the largest call
error {{results.prose.rep08_tau_call_err:.1%}}, so the tenor is not the explanation.

Every spline Pi sits inside its model-free bounds on both dates, which is Malz's sanity check on the interpolation."""),

("md", """## 4. Malz's Figure 2: the 21 December 2012 smile

Page 13 prints the Bloomberg smile behind Figure 2 but no output numbers, so this is a check by eye: the smile with
its clamped spline, then the distribution and density it implies."""),

("code", """fig("fig2_malz_figure2.png")"""),

("md", """The spline runs flat beyond the first and last points, as designed, and the density has the shape of Malz's
Figure 2: a main mode just above the forward and a second, smaller hump in the left tail between the 0.8 and 0.9
knots. Malz explains that hump on p.14. The low-strike vols are the highest on the smile, which holds the call
function up and raises the density there, and a knot forces an inflection where the smile goes from steep to flat,
which opens a dip next to it. He calls it both an authentic result and an artifact of the technique, and a larger D
smooths it away."""),

("md", """## 5. SPY: the forward and the discount factor

Black's formula needs the forward and the discount factor for each expiry. I registered a regression of C - P on K
over strikes within {{config.application.parity_band:.0%}} of spot, where put-call parity says C - P = DF F - DF K. The cell
runs that regression for the 3-month expiry and compares it with the post hoc estimate."""),

("code", """e = res["prose"]["e91"]
spot = float(meta["spot"])
ex = apply.clean(q[q["expiry"] == e], cfg["application"])
c, p = ex[ex["type"] == "call"], ex[ex["type"] == "put"]
ols = apply.parity(c, p, spot, cfg["application"]["parity_band"])
rates = data.tbills(cfg, meta["asof"])
tau = res["prose"]["s91"]["tau"]
DF = np.exp(-data.rate_for(rates, res["prose"]["s91"]["days"]) * tau)
print("registered OLS:  DF", round(ols["DF"], 4), " implied r", f"{-np.log(ols['DF']) / tau:.2%}", " F", round(ols["F"], 2),
      " largest residual", round(ols["max_abs_resid"], 2))
print("post hoc:        DF", round(DF, 4), " T-bill r", f"{-np.log(DF) / tau:.2%}", " F", round(apply.parity_forward(c, p, spot, cfg["application"]["parity_band"], DF)["F"], 2))"""),

("md", """The registered regression fails outright. It gives a discount factor above 1 for every expiry (up to
{{results.prose.reg_DF_max:.3f}}), which means a negative interest rate, as low as {{results.prose.reg_r_min:.0%}} a year.
Two things in the quotes cause it. Some deep in-the-money calls have stale quotes about 12 points away from where
parity puts them, and in-the-money SPY puts are American, so they are worth more than the European put parity
assumes, and the gap grows with the strike. Both tilt the slope.

Malz finances at T-bill yields, so the post hoc version takes the discount factor from the FRED 4-week, 3-month and
6-month bill yields (continuously compounded rates of {{results.prose.r_tb_min:.2%}} to {{results.prose.r_tb_max:.2%}},
interpolated by maturity) and the forward as the median of K + (C - P) / DF across the same strikes, which ignores the
stale points. For the 3-month expiry that gives a forward of {{results.prose.s91.F:.2f}} and an implied dividend yield of
{{results.prose.s91.q:.2%}}. That yield also absorbs any gap between the T-bill rate and the financing rate built into
option prices, so I read it as a fitted carry rather than a dividend forecast."""),

("md", """## 6. SPY smiles and stale quotes

Each out-of-the-money quote is turned into a Black implied vol. Registered, every one of them becomes a spline knot.
The figure shows the four smiles; the circles are the knots of the post hoc version and the red crosses the quotes its
screen removed."""),

("code", """fig("fig3_spy_smiles.png")
tab("screen_sweep")"""),

("md", """All four smiles slope down steeply, the usual equity skew, and steeper for the shorter expiries: the 30-day
smile reaches {{results.prose.s30.iv_at_075:.0%}} at 0.75 of spot against an at-the-money vol of
{{results.prose.s30.atm_iv:.0%}}. The lowest
strike with a usable quote is at {{results.prose.x_min_min:.2f}} of spot, so the data reach well into the left tail.

Through hundreds of knots $1 apart, the registered spline follows every rounding error, and a few quotes are plainly
stale (a 182-day put at 674 priced 5 above its neighbours). Section 7 shows what that does to the density. The post
hoc version drops a quote when its vol sits off a local quadratic fit to its neighbours, then keeps one knot per
{{config.post_hoc.knot_step}} of moneyness, about the spacing of Malz's vendor smiles. The table lists the six screen
settings I tried. I chose the quadratic with the smallest floor because it gave the best holdout, so the post hoc
holdout figures in section 8 are optimistic. It removes {{results.prose.dropped_min}} to {{results.prose.dropped_max}}
quotes per expiry and leaves {{results.prose.knots_min}} to {{results.prose.knots_max}} knots."""),

("md", """## 7. The densities

With the smile and the forward in hand, the call function and its finite differences give the density for each
expiry. The table has the registered and the post hoc version side by side."""),

("code", """fig("fig4_spy_densities.png")
tab("application")"""),

("md", """Every density is skewed to the left (skewness from {{results.prose.skew_min:.1f}} to {{results.prose.skew_max:.1f}}) and
has a long, thin left tail, and the 3-month density falls off faster on the right than the lognormal with the same
at-the-money vol. {{results.prose.mode_above_F_all?The mode sits above the forward at every expiry, by|The mode is not above the forward at every expiry; it sits between}}
{{results.prose.mode_over_F_min:.1%}} {{results.prose.mode_above_F_all?to|and}} {{results.prose.mode_over_F_max:.1%}}{{results.prose.mode_above_F_all? (the market prices a modest rise as the most likely outcome and pays for it with a fat left tail)|}}. For the 3-month expiry the standard deviation of the log return is {{results.prose.s91.rn_vol:.1%}} a year
against an at-the-money vol of {{results.prose.s91.atm_iv:.1%}}; the gap is the tail.

Mass and mean {{results.claims.mean_forward?pass|do not both pass}} at every expiry: each density integrates to 1 and its
mean is the forward to within {{config.claims.mean_forward_tol:.2%}}, which is a check on the numerics more than on the data, since the call function
is built on that forward. The 182-day density is bimodal near the money. Malz finds multi-modal densities typical
for SPX and treats them as partly real and partly an artifact of the knots (p.13).

The negative-mass column shows the problem. Registered, the 182-day density has {{results.prose.reg_neg_182:.1%}} of its mass
below zero, because its spline bends around stale quotes. Post hoc it is {{results.prose.scr_neg_182:.1%}}."""),

("md", """## 8. Checks on the density

Four checks, each against something the density has to satisfy: Malz's model-free bounds, quotes the spline
never saw, the choice of step, and a case where the answer is known.

### Model-free bounds

Malz's bounds come straight from call differences between neighbouring strikes, with no spline. Registered I check
them at every quoted strike; the table below is the SPY version of his Table 1, at the quotes nearest his nine
moneyness levels for the 3-month expiry."""),

("code", """tab("spy_table1")"""),

("md", """At these nine strikes every Pi sits inside its bounds ({{results.post_hoc.spy_table1_in_bounds}} of
{{results.post_hoc.spy_table1_n}}), as in Malz's table. The top row cannot match its label: the highest quoted strike is
{{results.prose.spy_t1_x_top:.2f}} of spot, so the 1.2 row reuses a strike near the top of the data. The deltas run from
{{results.prose.s91.delta_lo:.2f}} to {{results.prose.s91.delta_hi:.2f}}, so the quotes reach far into both tails, and the
vega ratio falls to {{results.spy_table1.vega_ratio.0:.2f}} at the lowest of the nine strikes and
{{results.spy_table1.vega_ratio.8:.2f}} at the highest. Malz reads small end vegas as a sign that the extrapolation has
little influence.

The registered check over every quoted strike fails badly: only {{results.prose.reg_bounds_min:.0%}} to
{{results.prose.reg_bounds_max:.0%}} of strikes pass. With strikes $1 apart, a penny of rounding in two neighbouring
calls moves their difference, and so the bounds, by more than the width of the interval; at {{results.prose.reg_crossed_min}}
to {{results.prose.reg_crossed_max}} strikes per expiry the lower bound is above the upper one, which no Pi can satisfy.
On the post hoc knots, which are further apart, {{results.prose.scr_bounds_min:.0%}} to {{results.prose.scr_bounds_max:.0%}}
pass. The bounds are a useful check on smoothed vendor data and a poor one on raw quotes at fine strike spacing.

### Repricing quotes the spline never saw"""),

("code", """fig("fig7_holdout.png")"""),

("md", """Registered (fit on every other strike, price the rest), the share of held-out quotes repriced inside the bid-ask
spread falls to {{results.prose.reg_hold_min:.0%}} for the 182-day expiry, below my {{config.claims.holdout_share_min:.0%}}
bar, because the stale quotes are on both sides of the split. Post hoc, pricing every screened quote from
{{results.prose.knots_min}} to {{results.prose.knots_max}} knots, at least {{results.prose.scr_hold_min:.0%}} land inside the
spread at every expiry. Remember that the screen was chosen with this number in view.

### The finite-difference step"""),

("code", """fig("fig5_step_and_screen.png")
tab("step_scan")"""),

("md", """Malz picks the smallest D that keeps the density from going negative. On these quotes no step in my grid below
{{results.prose.nonneg_steps.0}} of the forward manages it, for any expiry. At 0.025 the post hoc densities keep
{{results.prose.e91_neg_scr:.2%}} negative mass for the 3-month expiry, mostly just inside the lowest strike, where the
clamp forces the steep put skew to flatten within one knot interval. A step of 0.10 removes the negative values but,
as the left panel shows, it also flattens the peak and fattens both shoulders. Malz reports that D = 0.025 and 0.10 give
tail-probability series that correlate {{targets.delta_robustness.corr_levels}} over his sample (p.15); I have one day, so
I cannot test that.

### A density with a known answer"""),

("code", """fig("fig8_synthetic.png")"""),

("md", """With a flat {{config.application.synthetic.sigma:.0%}} smile the right answer is the lognormal, and the method returns it
to within {{results.prose.syn_err:.2%}} of the peak. The small gap is the step: a second difference over D smooths the
density like averaging over a window of width 2D, which widens it slightly (implied volatility
{{results.prose.syn_vol:.2%}} instead of {{config.application.synthetic.sigma:.0%}})."""),

("md", """## 9. What the options price, against what has happened

Malz's tail-risk measure is the risk-neutral probability of a 20% fall over 3 months (p.15). I compare it, for every
expiry, with how often SPY's price has fallen 20% or more over the same calendar length since
{{results.snapshot.history_first}}, and the risk-neutral volatility with realized volatility."""),

("code", """fig("fig6_tail.png")
tab("tail")"""),

("md", """The options price a fall of 20% or more within 3 months at {{results.prose.tail91:.2%}}. In
{{results.prose.h91.n:,}} overlapping 3-month windows since {{results.snapshot.history_first:.4}}, SPY fell that much
{{results.prose.hist91:.2%}} of the time, so the risk-neutral probability is about {{results.prose.tail91_ratio:.1f}} times
the historical frequency. Across the four expiries the ratio runs from {{results.prose.tail_ratio_min:.1f}} to
{{results.prose.tail_ratio_max:.1f}}. Risk-neutral volatility ({{results.prose.rn_vol_min:.1%}} to
{{results.prose.rn_vol_max:.1%}}) is above the {{results.prose.rv:.1%}} realized over the last year at every expiry.

This is not a forecast that crashes are three times likelier than history says. A risk-neutral probability is a
price: it is the real-world probability reweighted by how much investors dislike losing money in that state, so
insurance against a crash costs more than its actuarial value. The ratio measures that premium, and it is the
variance risk premium in another form. Two caveats on the history side: the overlapping windows hold far fewer
independent observations than their count suggests, and the 3-month windows that contain such a fall start in
{{results.prose.h91.years_str}}, so they come from a handful of episodes.

The first percentile of the 3-month return, Malz's other tail measure, is {{results.prose.var99_91:.1%}} below spot.
That is beyond the lowest quoted strike ({{results.prose.s91.x_min:.2f}} of spot), so it rests on the flat
extrapolation. This is why Malz prefers the 20% probability, which sits inside the data."""),

("md", """## 10. Re-evaluation

The claims first, scored on the registered version, then what replicates, what does not and why.

### Claims"""),

("code", """tab("claims")"""),

("md", """### What replicates

The recipe itself: Black-Scholes values, deltas, vega ratios, bounds and spline Pi reproduce the 2014 block of
Table 1 to four decimals, and the 2008 block once its dividend yield is fitted. The 21 December 2012 density has the
left-tail hump Malz describes. On SPY the density integrates to one, has the forward as its mean, passes the
model-free bounds on Malz's nine-strike layout, recovers a lognormal from a flat smile, and gives a 3-month chance
of a 20% fall of a few percent, which is where Malz's series sat when he wrote (p.15).

### What does not, and why, most likely cause first

1. Four Table 1 claims (calls, deltas, vega ratios, bounds) fail because of the 2008 block alone. Its printed
   dividend yield does not produce its printed calls; a yield {{results.prose.rep08_q_gap:.2%}} lower does. This is an
   input discrepancy in the paper, not a failure of the method.
2. The bounds share. On raw quotes $1 apart, penny rounding makes the bounds cross, so the registered check at every
   quoted strike cannot pass. It works on the coarser grid the bounds were designed for.
3. The registered holdout at 182 days ({{results.prose.reg_hold_182:.0%}}). Stale quotes, which the registered version had
   no way to remove.

### What I got wrong

I registered a parity regression without thinking about American puts or stale quotes, and it produced negative
interest rates; Malz's own choice of T-bill financing was the better plan and was in the paper all along. I also
assumed that more knots would mean a better smile. With an interpolating spline it is the opposite: every knot is
honoured exactly, so noise becomes curvature and curvature becomes density. My first stale-quote screen threw away
real wing quotes, and I only saw it on the smile plot.

### Against my proposal

Everything in the plan was done except the parity forward, which I replaced for the reason above. The proposal named
stale yfinance quotes and American exercise as risks; both happened and both mattered more than I expected.

### Changes after pre-registration

All in the `post_hoc` block of config.yaml and in HISTORY.md: T-bill discount factors with a median parity forward,
the stale-quote screen (chosen from six settings by its holdout), one knot per {{config.post_hoc.knot_step}} of
moneyness, the 2008 rates fitted to the calls, an SPY version of Table 1, and the first-percentile measure. Every
registered number is still reported, and every claim in the table is scored on the registered version.

### If I took this further

Build the tail-probability time series of Malz's Figure 3 from daily snapshots, which needs historical option data
(OptionMetrics through WRDS). Strip the early-exercise premium from the puts with a binomial model instead of relying
on out-of-the-money quotes. Compare the clamped spline with an arbitrage-free smile parameterization such as SVI,
which avoids negative densities by construction.

### Limitations

One end-of-day snapshot; yfinance quotes with no exchange timestamps for the bid and ask; American options treated as
European; a post hoc screen chosen with its own test in view; and history from a single index over three decades."""),

("md", """## 11. Wrap up

What do option prices say the market expects? For the next three months the SPY chain prices a density centred just
above the forward, skewed hard to the left, with a {{results.prose.tail91:.1%}} chance of a fall of 20% or more, about
{{results.prose.tail91_ratio:.0f}} times the historical rate. That gap is the price of crash insurance rather than a
forecast. Malz's recipe reproduces his own table where its inputs are consistent, and it works on raw quotes once
the quotes are treated the way his vendor data already were: discounted at T-bill rates, cleared of stale prices and
sampled a few moneyness points apart.

## References

- Malz, A. M. (2014). A Simple and Reliable Way to Compute Option-Based Risk-Neutral Distributions. Federal Reserve
  Bank of New York Staff Reports no. 677.
- Breeden, D. T. and Litzenberger, R. H. (1978). Prices of State-Contingent Claims Implicit in Option Prices.
  Journal of Business 51(4), 621-651.
- Black, F. and Scholes, M. (1973). The Pricing of Options and Corporate Liabilities. Journal of Political Economy
  81(3), 637-654.
- Black, F. (1976). The Pricing of Commodity Contracts. Journal of Financial Economics 3(1-2), 167-179.
- Klugman, S. A., Panjer, H. H. and Willmot, G. E. (2008). Loss Models: From Data to Decisions, 3rd ed. Wiley (the
  clamped spline recipe Malz cites)."""),
]

CURRENCY = re.compile(r"(?<![\\$])\$(?=\d[\d,]*(?:\.\d+)?(?![\d\\^_{}]))")


def escape_dollars(md: str) -> str:
    """Write "$5" as "\\$5" so Jupyter and GitHub do not read two amounts as one formula.

    Code and any paragraph with real math (a backslash, ^, _ or braces between dollar signs) are left as they are.
    """
    chunks = re.split(r"(```.*?```)", md, flags=re.S)
    for i, chunk in enumerate(chunks):
        if chunk.startswith("```"):
            continue
        paras = re.split(r"(\n\s*\n)", chunk)
        for j, para in enumerate(paras):
            if re.search(r"\$[^$\n]*[\\^_{}][^$\n]*\$", re.sub(r"`[^`\n]*`", "", para)):
                continue
            bits = re.split(r"(`[^`\n]*`)", para)
            paras[j] = "".join(b if b.startswith("`") else CURRENCY.sub(r"\\$", b) for b in bits)
        chunks[i] = "".join(paras)
    return "".join(chunks)


def build(ctx: dict) -> nbf.NotebookNode:
    cells = []
    for kind, text in CELLS:
        if kind == "md":
            cells.append(nbf.v4.new_markdown_cell(escape_dollars(render_text(text, ctx))))
        else:
            cells.append(nbf.v4.new_code_cell(text))
    nb = nbf.v4.new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    return nb


def markdown_of(nb) -> list[str]:
    return [c["source"] for c in nb["cells"] if c["cell_type"] == "markdown"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    nb = build(load_context(ROOT))
    if args.check:
        current = nbf.read(OUT, as_version=4) if OUT.exists() else None
        if current is None or markdown_of(current) != markdown_of(nb):
            print("out of date:", OUT.relative_to(ROOT))
            sys.exit(1)
        print("up to date")
    else:
        OUT.parent.mkdir(exist_ok=True)
        nbf.write(nb, OUT)
        print(OUT.relative_to(ROOT))
