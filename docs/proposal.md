# Proposal: what do option prices say about the market's next three months?

Written before downloading any option data.

## Question

Breeden and Litzenberger (1978) showed that the second derivative of call prices with respect to the strike is the
risk-neutral density of the future price, discounted. Turning that into a usable density from real quotes is the
hard part, and Malz (2014, New York Fed Staff Report 677) gives a short recipe for it: interpolate the implied
volatility smile with a clamped cubic spline, price calls with Black-Scholes at the interpolated vols, and
difference the prices. I want to check that the recipe reproduces Malz's own printed numbers, and then use it on
today's SPY options to ask what the market is pricing for the next one to six months, especially in the left tail.

## What I will replicate

Table 1 (printed p.27): for 3-month S&P 500 options on two dates, nine exercise prices each, the call values,
deltas, vega ratios, model-free bounds on the cumulative probability, and the spline-based cumulative probability
with a step of 0.025. I can only get the Breeden-Litzenberger (1978) paper through JSTOR, which I do not have, so I
take the theorem as Malz states it (his eqs. 1 to 3).

## What I will add

- The same recipe on a snapshot of today's SPY option chain at four tenors (about 1, 2, 3 and 6 months), with the
  forward and discount factor taken from put-call parity rather than assumed rates.
- Checks a density has to pass: it integrates to one, its mean is the forward, its cumulative probabilities sit
  inside the model-free bounds, and held-out quotes are repriced inside their bid-ask spread.
- A flat-volatility test, where the right answer (a lognormal) is known.
- Risk-neutral against historical: the risk-neutral probability of a 20% fall against how often SPY has fallen that
  much over the same horizon since 1993, and risk-neutral volatility against realized volatility.

## Data

Table 1 and the p.13 smile from the paper. Today's SPY chain and SPY daily prices from yfinance. The option
snapshot is a single moment; its timestamp goes into results.json.

## Known weaknesses

- The second Table 1 block (04Apr2014) has no printed rates, so I infer them from its own call values.
- yfinance quotes may be delayed or stale, and SPY options are American (early exercise value is small for the
  out-of-the-money options used).
- One snapshot, so nothing here is a time series like Malz's Figure 3.

## Pass bars

All fixed in config.yaml before any option data was downloaded.
