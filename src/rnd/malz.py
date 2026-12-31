"""Malz (2014): risk-neutral distribution from the implied volatility smile.

Black-Scholes valuation with continuous rates r and dividend yield q (Malz p.3), a clamped cubic spline through the
smile with flat extrapolation (Sect. 2.3), and finite differences of the call valuation function (Sect. 2.2):

    Pi(X) ~ 1 + e^{r tau} [c(X + D/2) - c(X - D/2)] / D
    pi(X) ~ e^{r tau} [c(X + D) + c(X - D) - 2 c(X)] / D^2
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq
from scipy.stats import norm


def bs_call(S, X, tau, sigma, r, q):
    S, X, sigma = np.asarray(S, float), np.asarray(X, float), np.asarray(sigma, float)
    sd = sigma * np.sqrt(tau)
    d1 = (np.log(S / X) + (r - q + 0.5 * sigma ** 2) * tau) / sd
    d2 = d1 - sd
    return S * np.exp(-q * tau) * norm.cdf(d1) - X * np.exp(-r * tau) * norm.cdf(d2)


def bs_delta(S, X, tau, sigma, r, q):
    d1 = (np.log(S / X) + (r - q + 0.5 * sigma ** 2) * tau) / (sigma * np.sqrt(tau))
    return np.exp(-q * tau) * norm.cdf(d1)


def bs_vega(S, X, tau, sigma, r, q):
    d1 = (np.log(S / X) + (r - q + 0.5 * sigma ** 2) * tau) / (sigma * np.sqrt(tau))
    return S * np.exp(-q * tau) * norm.pdf(d1) * np.sqrt(tau)


def black_call(F, K, tau, sigma, DF):
    """Call on a forward F with discount factor DF (equivalent to Black-Scholes with S e^{-q tau} = DF F)."""
    sd = sigma * np.sqrt(tau)
    d1 = (np.log(F / K) + 0.5 * sd ** 2) / sd
    return DF * (F * norm.cdf(d1) - K * norm.cdf(d1 - sd))


def implied_vol(price, F, K, tau, DF, call=True):
    """Black implied volatility of an out-of-the-money quote; nan if no root in (0.1%, 500%)."""
    target = price if call else price + DF * (F - K)     # put-call parity: C = P + DF (F - K)
    f = lambda s: black_call(F, K, tau, s, DF) - target  # noqa: E731
    try:
        return brentq(f, 1e-3, 5.0, xtol=1e-10)
    except ValueError:
        return np.nan


def clamped_smile(x, vol):
    """Clamped cubic spline (zero slope at the end knots) with flat extrapolation (Malz p.6)."""
    x, vol = np.asarray(x, float), np.asarray(vol, float)
    cs = CubicSpline(x, vol, bc_type=((1, 0.0), (1, 0.0)))

    def f(z):
        z = np.asarray(z, float)
        return np.where(z < x[0], vol[0], np.where(z > x[-1], vol[-1], cs(np.clip(z, x[0], x[-1]))))
    return f


def cdf(call_fn, X, D, r, tau):
    return 1 + np.exp(r * tau) * (call_fn(X + D / 2) - call_fn(X - D / 2)) / D


def pdf(call_fn, X, D, r, tau):
    return np.exp(r * tau) * (call_fn(X + D) + call_fn(X - D) - 2 * call_fn(X)) / D ** 2


def bounds(X, calls, r, tau):
    """Malz p.12: model-free bounds on Pi at the data's exercise prices from successive call differences.
    Returns (lower, upper) arrays aligned with X."""
    X, calls = np.asarray(X, float), np.asarray(calls, float)
    step = 1 + np.exp(r * tau) * np.diff(calls) / np.diff(X)     # upper bound on Pi(X_{i-1}), lower bound on Pi(X_i)
    lower = np.concatenate([[0.0], step])
    upper = np.concatenate([step, [1.0]])
    return lower, upper
