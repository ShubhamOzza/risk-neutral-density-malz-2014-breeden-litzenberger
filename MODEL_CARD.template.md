# Method card: risk-neutral density from an implied volatility smile

<!-- MODEL_CARD.md is generated from MODEL_CARD.template.md by tools/render.py. -->

Malz's (2014) recipe: a clamped cubic spline through the implied volatility smile with flat extrapolation,
Black-Scholes call values at the fitted vols, and finite differences of the call function in the strike (Breeden and
Litzenberger 1978) for the risk-neutral distribution and density.

## Intended use

Reading what a set of option prices implies about the distribution of the underlying at one expiry: tail
probabilities, quantiles, skewness, and how they compare with history. It also gives Malz's diagnostics (deltas,
vega ratios, model-free bounds) for judging how far the result leans on extrapolation.

## Out of scope

It is not a forecast. A risk-neutral probability is a price that includes investors' aversion to losses in that
state, so it is not the real-world chance of the event. It is not an investment recommendation.

## Data

Malz's Table 1 inputs and p.13 smile; the SPY option chain at the close of {{results.snapshot.asof}} from yfinance
({{results.snapshot.n_raw_quotes}} quotes, four expiries of {{results.prose.days_str}} days); FRED T-bill yields; SPY daily
closes from {{results.snapshot.history_first}}.

## Evaluation

All pass bars were fixed in config.yaml before any option data was downloaded. {{results.prose.claims_held}} of
{{results.prose.claims_total}} claims hold. A flat smile returns the lognormal within {{results.prose.syn_err:.2%}} of its
peak. Post hoc, at least {{results.prose.scr_hold_min:.0%}} of quotes that are not spline knots are repriced inside their
bid-ask spread at every expiry (optimistic, since the screen was chosen by this number). The failures and their
causes are in README.md and the notebook.

## Limitations

Needs clean, reasonably spaced quotes: on raw quotes $1 apart the interpolating spline turns noise into negative
density. Some negative mass remains at Malz's step of {{config.method.delta_step}} of the forward, and only {{results.prose.nonneg_steps.0}} removes it, at the cost of a
flatter peak. American options are treated as European. One snapshot only.
