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
option chain at the close of 2026-12-30 for expiries of 30, 58, 91 and 182 days.

Start with the notebook: [`notebooks/Risk_Neutral_Density_Replication.ipynb`](notebooks/Risk_Neutral_Density_Replication.ipynb). Every number here and there is read
from `reports/results.json`; the tests fail if either document falls out of date.

## Results in one table

8 of 14 pre-registered claims hold. Every claim is scored on
the registered version.

| Claim | Result |
|---|---|
| Table 1 call values within 0.5% (0.01 below 2), both dates | fails |
| Table 1 deltas within 0.001, both dates | fails |
| Table 1 vega ratios within 0.001, both dates | fails |
| Table 1 model-free bounds within 0.001, both dates | fails |
| Table 1 spline Pi(X) within 0.005, both dates | holds |
| My Pi(X) inside my own bounds at every Table 1 strike, both dates | holds |
| SPY density integrates to 1 within 0.01, every expiry | holds |
| SPY density mean within 0.25% of the forward, every expiry | holds |
| SPY Pi(X) inside the model-free bounds at 95% of quoted strikes, every expiry | fails |
| Held-out SPY quotes repriced inside the bid-ask spread at 90% or more, every expiry | fails |
| SPY risk-neutral density skewed left, every expiry | holds |
| Risk-neutral chance of a 20% fall (3-month) above its historical frequency | holds |
| Risk-neutral volatility above trailing one-year realized volatility, every expiry | holds |
| Flat-smile test returns the lognormal density within 2% of its peak | holds |

## Table 1 against the paper (printed p.27)

| Date and inputs | r | q | Calls inside tolerance | Largest call error | Largest delta error | Largest vega-ratio error | Largest bound error | Largest Pi error |
|---|---|---|---|---|---|---|---|---|
| 7 Aug 2008, footnote rates (registered) | 1.6750% | 2.4377% | 6 of 9 | 0.808% | 0.0015 | 0.0025 | 0.0014 | 0.0019 |
| 7 Aug 2008, rates fitted to the calls (post hoc) | 1.6805% | 2.3048% | 9 of 9 | 0.002% | 0.0001 | 0.0000 | 0.0001 | 0.0015 |
| 4 Apr 2014, rates fitted to the calls (registered) | 0.0300% | 1.9631% | 9 of 9 | 0.002% | 0.0000 | 0.0000 | 0.0001 | 0.0032 |

## SPY: the density at each expiry

Registered (every out-of-the-money quote is a spline knot) and post hoc (stale quotes screened, one knot per
0.025 of strike over spot). Discount factors come from T-bill yields in both, for the reason
below.

| Version | Expiry | Days | Quotes | Forward | r | q | ATM vol | RN vol | Skew | Excess kurtosis | Knots | Negative mass | Pi in bounds | Holdout in spread | P(fall 20%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| registered | 2027-01-29 | 30 | 145 | 729.29 | 4.20% | 4.73% | 14.4% | 18.0% | -2.98 | 18.9 | 145 | 0.30% | 38% | 100% | 0.57% |
| registered | 2027-02-26 | 58 | 179 | 731.74 | 4.30% | 2.47% | 14.9% | 18.7% | -2.58 | 11.2 | 179 | 0.69% | 42% | 100% | 1.54% |
| registered | 2027-03-31 | 91 | 198 | 733.24 | 4.41% | 2.42% | 15.2% | 20.5% | -3.42 | 20.3 | 198 | 0.98% | 41% | 95% | 2.88% |
| registered | 2027-06-30 | 182 | 160 | 740.18 | 4.62% | 1.73% | 16.9% | 20.6% | -1.96 | 4.9 | 160 | 12.40% | 47% | 87% | 6.25% |
| screened | 2027-01-29 | 30 | 142 | 729.29 | 4.20% | 4.73% | 14.3% | 18.0% | -2.98 | 18.9 | 16 | 0.35% | 88% | 100% | 0.54% |
| screened | 2027-02-26 | 58 | 177 | 731.74 | 4.30% | 2.47% | 15.0% | 18.8% | -2.58 | 11.2 | 17 | 0.95% | 88% | 100% | 1.45% |
| screened | 2027-03-31 | 91 | 194 | 733.24 | 4.41% | 2.42% | 15.4% | 20.1% | -3.00 | 14.9 | 23 | 0.65% | 87% | 99% | 2.90% |
| screened | 2027-06-30 | 182 | 154 | 740.18 | 4.62% | 1.73% | 16.8% | 20.5% | -1.96 | 4.9 | 22 | 2.42% | 91% | 98% | 6.23% |

## Options against history

| Expiry | Days | Risk-neutral | Historical | Ratio | 1st percentile return | RN vol | Realized vol (1y) |
|---|---|---|---|---|---|---|---|
| 2027-01-29 | 30 | 0.54% | 0.33% | 1.6 | -15.6% | 18.0% | 15.9% |
| 2027-02-26 | 58 | 1.45% | 0.76% | 1.9 | -30.9% | 18.8% | 15.9% |
| 2027-03-31 | 91 | 2.90% | 0.97% | 3.0 | -41.7% | 20.1% | 15.9% |
| 2027-06-30 | 182 | 6.23% | 2.43% | 2.6 | -41.5% | 20.5% | 15.9% |

## What matched and what did not

- The 4 April 2014 block of Table 1 reproduces: calls within 0.002% and the spline
  Pi within 0.0032, with r and q fitted to the printed calls as registered.
- The 7 August 2008 block misses with the footnote's rates (largest call error
  0.81%), which fails four registered claims. A dividend yield
  0.13% lower than the printed 2.4377% brings every cell inside
  tolerance, so the printed footnote and the printed table disagree.
- The registered put-call parity regression gave discount factors above 1 (negative rates) on SPY, because of stale
  deep in-the-money quotes and the early-exercise value of American puts. The post hoc version discounts at T-bill
  yields, as Malz does, and takes the median parity forward.
- With every $1 strike as a knot, stale quotes and penny rounding bend the spline: the registered 182-day density
  has 12.4% negative mass and its holdout falls to 87%. Post hoc
  these are 2.4% and 98%; the screen setting was chosen by its
  holdout, so the post hoc holdout is optimistic.
- The model-free bounds pass at all 9 strikes of an SPY version of Table 1 but at only
  38% to 47% of all quoted strikes, where penny rounding
  makes neighbouring bounds cross.
- Every SPY density is skewed left. The 3-month chance of a 20% fall is 2.90%, about
  3.0 times SPY's historical frequency of 0.97% since
  1993, and risk-neutral volatility is above the 15.9% realized over the
  past year at every expiry. The gap is what investors pay for crash insurance; it is not a forecast of more crashes.

## Changes after pre-registration

All in the `post_hoc` block of `config.yaml` and in `HISTORY.md`: T-bill discounting with a median parity forward;
a stale-quote screen chosen from six settings (all six in `reports/results.json`); one knot per
0.025 of moneyness; the 2008 rates refitted to the printed calls; an SPY version of Table 1; and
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
PYTHONPATH=src python -m rnd.run_all      # about 6 seconds once prices are cached
python tools/render.py                    # README.md, MODEL_CARD.md and docs/index.html
python tools/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb
pytest -q
```

## Data

Table 1, its footnote and the p.13 smile from the paper. The SPY option chain (1575 quotes,
SPY at 729.61) from yfinance at the close of 2026-12-30, committed in `reports/`.
SPY daily closes from yfinance, 1993-01-29 to 2026-12-30, and FRED
T-bill yields (DTB4WK, DTB3, DTB6), both cached in `data/` and not committed.

## Limitations

- One end-of-day snapshot, so no time series like Malz's Figure 3.
- yfinance quotes can be stale; SPY options are American and are treated as European out of the money.
- The post hoc screen was chosen with its own holdout in view.
- I could not get Breeden and Litzenberger (1978) without JSTOR, so the theorem is taken as Malz states it.

Paper: https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr677.pdf. Project page: https://shubhamozza.github.io/risk-neutral-density-malz-2014-breeden-litzenberger/. Portfolio:
https://shubhamozza.github.io/shubhamoza.github.io/.
