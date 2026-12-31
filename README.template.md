# What do option prices say the market expects? A replication of Malz (2014) on risk-neutral densities

<!-- README.md is generated from README.template.md by tools/render.py. Edit the template, not README.md. -->

A replication of Malz (2014), "A Simple and Reliable Way to Compute Option-Based Risk-Neutral Distributions"
(Federal Reserve Bank of New York Staff Reports no. 677), which turns the Breeden and Litzenberger (1978) result into
a recipe for real option quotes, done as an independent project for my portfolio. The idea came from an Instagram
post of quant project ideas (recovering the risk-neutral density from option prices); no code was taken from it.

Breeden and Litzenberger showed that the second derivative of the call price with respect to the strike is the
discounted density of the future price that the market is pricing. Malz gets that derivative from a few implied
vols: a clamped cubic spline through the smile, Black-Scholes values at the fitted vols, and finite differences. I
rebuilt his Table 1 cell by cell, ran his 21 December 2012 smile through the recipe, and applied it to the SPY
option chain at the close of {{results.snapshot.asof}} for expiries of {{results.prose.days_str}} days.

Start with the notebook: [`notebooks/Risk_Neutral_Density_Replication.ipynb`](notebooks/Risk_Neutral_Density_Replication.ipynb). Every number here and there is read
from `reports/results.json`; the tests fail if either document falls out of date.

## Results in one table

{{results.prose.claims_held}} of {{results.prose.claims_total}} pre-registered claims hold. Every claim is scored on
the registered version.

{{table:claims}}

## Table 1 against the paper (printed p.27)

{{table:rep_errors}}

## SPY: the density at each expiry

Registered (every out-of-the-money quote is a spline knot) and post hoc (stale quotes screened, one knot per
{{config.post_hoc.knot_step}} of strike over spot). Discount factors come from T-bill yields in both, for the reason
below.

{{table:application}}

## Options against history

{{table:tail}}

## What matched and what did not

- The 4 April 2014 block of Table 1 reproduces: calls within {{results.prose.rep14_call_max_rel:.3%}} and the spline
  Pi within {{results.prose.rep14_pi_max:.4f}}, with r and q fitted to the printed calls as registered.
- The 7 August 2008 block misses with the footnote's rates (largest call error
  {{results.prose.rep08_call_max_rel:.2%}}), which fails four registered claims. A dividend yield
  {{results.prose.rep08_q_gap:.2%}} lower than the printed {{targets.table1.inputs.07Aug2008.q:.4%}} brings every cell inside
  tolerance, so the printed footnote and the printed table disagree.
- The registered put-call parity regression gave discount factors above 1 (negative rates) on SPY, because of stale
  deep in-the-money quotes and the early-exercise value of American puts. The post hoc version discounts at T-bill
  yields, as Malz does, and takes the median parity forward.
- With every $1 strike as a knot, stale quotes and penny rounding bend the spline: the registered 182-day density
  has {{results.prose.reg_neg_182:.1%}} negative mass and its holdout falls to {{results.prose.reg_hold_182:.0%}}. Post hoc
  these are {{results.prose.scr_neg_182:.1%}} and {{results.prose.scr_hold_182:.0%}}; the screen setting was chosen by its
  holdout, so the post hoc holdout is optimistic.
- The model-free bounds pass at all {{results.post_hoc.spy_table1_n}} strikes of an SPY version of Table 1 but at only
  {{results.prose.reg_bounds_min:.0%}} to {{results.prose.reg_bounds_max:.0%}} of all quoted strikes, where penny rounding
  makes neighbouring bounds cross.
- Every SPY density is skewed left. The 3-month chance of a 20% fall is {{results.prose.tail91:.2%}}, about
  {{results.prose.tail91_ratio:.1f}} times SPY's historical frequency of {{results.prose.hist91:.2%}} since
  {{results.snapshot.history_first:.4}}, and risk-neutral volatility is above the {{results.prose.rv:.1%}} realized over the
  past year at every expiry. The gap is what investors pay for crash insurance; it is not a forecast of more crashes.

## Changes after pre-registration

All in the `post_hoc` block of `config.yaml` and in `HISTORY.md`: T-bill discounting with a median parity forward;
a stale-quote screen chosen from six settings (all six in `reports/results.json`); one knot per
{{config.post_hoc.knot_step}} of moneyness; the 2008 rates refitted to the printed calls; an SPY version of Table 1; and
the first-percentile return. Registered numbers are reported alongside.

## What is in the repo

| Path | What it is |
|---|---|
| `notebooks/Risk_Neutral_Density_Replication.ipynb` | the write-up, executed, every step explained |
| `src/rnd/` | the method (`malz.py`), Table 1 (`replicate.py`), data (`data.py`), the SPY application (`apply.py`), figures, runner |
| `config.yaml` | every setting, committed before any option data was downloaded, plus the labelled `post_hoc` block |
| `paper/targets.json` | the paper's numbers with page references |
| `reports/results.json` | every result |
| `reports/spy_chain_snapshot.csv.gz` | the option quotes behind every SPY number |
| `figures/` | the eight figures |
| `docs/proposal.md`, `docs/index.html` | the plan written first; the project page |
| `HISTORY.md`, `MODEL_CARD.md` | research log with mistakes; what the method is for and not for |
| `tests/` | formula checks, a lognormal check, stored results, README and notebook sync tests |

## How to run it

```
pip install -r requirements.txt
PYTHONPATH=src python -m rnd.run_all      # about {{results.prose.runtime_s:.0f}} seconds once prices are cached
python tools/render.py                    # README.md, MODEL_CARD.md and docs/index.html
python tools/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
pytest -q
```

## Data

Table 1, its footnote and the p.13 smile from the paper. The SPY option chain ({{results.snapshot.n_raw_quotes}} quotes,
SPY at {{results.snapshot.spot:.2f}}) from yfinance at the close of {{results.snapshot.asof}}, committed in `reports/`.
SPY daily closes from yfinance, {{results.snapshot.history_first}} to {{results.snapshot.history_last}}, and FRED
T-bill yields (DTB4WK, DTB3, DTB6), both cached in `data/` and not committed.

## Limitations

- One end-of-day snapshot, so no time series like Malz's Figure 3.
- yfinance quotes can be stale; SPY options are American and are treated as European out of the money.
- The post hoc screen was chosen with its own holdout in view.
- I could not get Breeden and Litzenberger (1978) without JSTOR, so the theorem is taken as Malz states it.

Paper: {{config.paper.url}}. Project page: https://shubhamozza.github.io/risk-neutral-density-malz-2014-breeden-litzenberger/. Portfolio:
https://shubhamozza.github.io/shubhamoza.github.io/.
