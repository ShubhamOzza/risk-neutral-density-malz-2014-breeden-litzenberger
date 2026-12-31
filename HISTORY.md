# Research log

One entry per commit, mistakes included.

## 1. Pre-registration (config.yaml, targets and the proposal)

Wrote docs/proposal.md, config.yaml and paper/targets.json before downloading any option data. Table 1 of Malz
(2014) was transcribed into targets.json by a script that reads the extracted PDF text, so no cell was typed by
hand.

Planned this project around Breeden and Litzenberger (1978), but I cannot get that paper without JSTOR, and it is a
theorem rather than a set of numbers to match. Malz (2014) is free, states the theorem (his eqs. 1 to 3), and prints
inputs and outputs I can check, so it is the paper replicated here.

Reading the paper closely: Table 1's second block is dated 04Apr2014, but its footnote gives inputs for 21Dec2012,
which is also the date of the p.13 smile, and the 04Apr2014 vols differ from that smile. So no rates are printed for
the second block; config.yaml says how I infer them. The footnote forwards imply tenors of about 0.245 and 0.247
years, not exactly 0.25, so I use 0.25 as registered and report the implied value too.

## 2. Code, results and figures

Wrote the package in src/rnd: malz.py (Black-Scholes, Black, implied vol, clamped spline, finite differences,
model-free bounds), replicate.py (Table 1), data.py (yfinance chain and prices, FRED T-bill yields), apply.py (one
expiry at a time), figures.py and run_all.py. One run writes reports/results.json and eight figures in a few seconds.

Table 1. The 4 Apr 2014 block reproduces every printed cell once r and q are fitted to the nine printed calls, as
registered. The 7 Aug 2008 block does not: with the footnote rates the calls miss by up to 0.8% and the deltas,
vega ratios and bounds miss my tolerances at several strikes, so four registered claims fail. Fitting r and q to the
2008 calls as well (post hoc) brings every cell inside tolerance with a dividend yield about 0.13 points below the
footnote's 2.4377%. The footnote forward agrees with the footnote yield, so the table looks computed with a slightly
different dividend input than the one printed. I cannot tell which from the paper.

SPY. The snapshot is the close of 2026-12-30 (the session ran before the 31 Dec open). Three things went wrong on
the first run and are recorded in config.yaml under post_hoc:

- The registered parity regression gave discount factors above 1 for every expiry, i.e. negative rates. Looking at
  the quotes: some deep in-the-money calls carry stale bid-ask quotes about 12 points off, and in-the-money SPY puts
  are American, so their early-exercise premium tilts C - P. Malz finances at 3-month T-bill yields (p.13), so the
  discount factor now comes from FRED T-bill yields and the forward is the median of K + (C - P) / DF.
- With every quote as a spline knot the densities came out jagged and, for the 182-day expiry, about 12% of the
  probability mass was negative. A few stale out-of-the-money quotes (a put at 674 priced 5 above its neighbours)
  and penny rounding on $1 strikes do this to an interpolating spline. Malz's inputs are vendor smiles a few
  moneyness points apart, so the post hoc version screens stale quotes and uses one knot per 2.5% of moneyness.
- My first screen compared each vol to a rolling median and threw away whole stretches of the steep put wing. I
  replaced it with a local fit and tried six settings (line or quadratic, three floors). I picked the quadratic with
  the smallest floor because it gave the best holdout, so the post hoc holdout number is optimistic. All six are in
  the screen_sweep table.

Both versions are reported. Even after the fixes the density at step 0.025 F keeps a little negative mass at every
expiry, mostly just inside the lowest strike, where the clamped spline bends from a steep skew to flat. Only the
largest step in the grid, 0.10 F, gives a density with no negative values, which is the trade-off Malz describes
on pp.11 and 14.

## 3. Notebook, README, model card, project page, tests and card

Wrote the notebook (tools/make_notebook.py, executed with nbconvert), README, MODEL_CARD and docs/index.html from
templates, the portfolio card, and eleven tests: Black against Black-Scholes, implied vol round trips, the clamp,
finite differences on a lognormal, the bounds bracketing a known distribution, parity on clean synthetic quotes, the
quote screen, the 2014 block of Table 1, stored results, and the two sync checks.

The screen test caught a bug in my own screen. With every quote judged against a fit that still included its
neighbours, one stale quote pulled the fits next to it off line and took good quotes out with it (up to 22 per
expiry). The screen now drops only the worst quote, refits and repeats. It removes 2 to 6 quotes per expiry instead
and keeps the same chosen setting; the sweep table was rerun with the new rule.

Checking the notebook's sentences against the data changed several of them: the strike spacing is "as little as $1"
rather than "$1 near the money and $5 further out", the claim that the implied dividend yield was close to SPY's
actual yield was removed (it also absorbs any gap between T-bill and option financing rates), and the years of the
historical 20% falls are now read from the data instead of typed.
