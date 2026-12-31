import json
import subprocess
import sys

import numpy as np
import pytest
from scipy.stats import norm

from conftest import ROOT
from rnd import apply, malz, replicate
from rnd.config import load_config, load_targets

PY = sys.executable
CFG = load_config()


def test_black_equals_black_scholes():
    S, K, tau, sig, r, q = 100.0, np.array([80.0, 100.0, 120.0]), 0.5, 0.25, 0.04, 0.015
    F, DF = S * np.exp((r - q) * tau), np.exp(-r * tau)
    assert np.allclose(malz.black_call(F, K, tau, sig, DF), malz.bs_call(S, K, tau, sig, r, q))


def test_implied_vol_round_trip_for_calls_and_puts():
    F, DF, tau = 100.0, 0.99, 0.25
    for K, call in ((90.0, False), (110.0, True)):
        c = malz.black_call(F, K, tau, 0.31, DF)
        price = c if call else c - DF * (F - K)
        assert malz.implied_vol(price, F, K, tau, DF, call=call) == pytest.approx(0.31, abs=1e-8)


def test_clamped_spline_is_flat_at_and_beyond_the_ends():
    x, v = np.array([0.8, 0.9, 1.0, 1.1, 1.2]), np.array([0.3, 0.25, 0.2, 0.18, 0.17])
    f = malz.clamped_smile(x, v)
    assert f(0.5) == pytest.approx(0.3) and f(1.6) == pytest.approx(0.17)
    h = 1e-6
    assert (f(0.8 + h) - f(0.8)) / h == pytest.approx(0.0, abs=1e-3)
    assert np.allclose(f(x), v)


def test_finite_differences_recover_the_lognormal():
    F, sig, tau = 100.0, 0.2, 0.25
    call = lambda K: malz.black_call(F, np.asarray(K, float), tau, sig, 1.0)  # noqa: E731
    K = np.linspace(60, 160, 501)
    true = norm.pdf(np.log(K / F), -0.5 * sig ** 2 * tau, sig * np.sqrt(tau)) / K
    assert np.abs(malz.pdf(call, K, 0.5, 0.0, tau) - true).max() < 1e-3 * true.max()
    assert np.trapezoid(malz.pdf(call, K, 0.5, 0.0, tau), K) == pytest.approx(1.0, abs=2e-3)


def test_bounds_bracket_the_true_cdf():
    F, sig, tau = 100.0, 0.2, 0.25
    K = np.arange(70.0, 131.0, 5.0)
    c = malz.black_call(F, K, tau, sig, 1.0)
    lo, up = malz.bounds(K, c, 0.0, tau)
    true = norm.cdf((np.log(K / F) + 0.5 * sig ** 2 * tau) / (sig * np.sqrt(tau)))
    assert np.all(lo <= true + 1e-12) and np.all(true <= up + 1e-12)


def test_parity_forward_on_clean_synthetic_quotes():
    import pandas as pd
    F, DF, tau, S = 102.0, 0.98, 0.5, 100.0
    K = np.arange(90.0, 111.0, 1.0)
    c = malz.black_call(F, K, tau, 0.2, DF)
    p = c - DF * (F - K)
    calls = pd.DataFrame({"strike": K, "mid": c})
    puts = pd.DataFrame({"strike": K, "mid": p})
    ols = apply.parity(calls, puts, S, 0.1)
    assert ols["DF"] == pytest.approx(DF, abs=1e-9) and ols["F"] == pytest.approx(F, abs=1e-6)
    assert apply.parity_forward(calls, puts, S, 0.1, DF)["F"] == pytest.approx(F, abs=1e-9)


def test_screen_drops_a_stale_quote_and_keeps_a_smooth_wing():
    import pandas as pd
    k = np.arange(500.0, 760.0, 5.0)
    iv = 0.15 + 0.6 * (1 - k / 730) ** 2 + 0.3 * (1 - k / 730)
    iv[20] += 0.05
    sc = CFG["post_hoc"]["iv_screen"]
    kept, dropped = apply.screen(pd.DataFrame({"strike": k, "iv": iv}), sc["window"], sc["z"], sc["floor"], sc["deg"])
    assert list(dropped["strike"]) == [k[20]]


def test_table1_2014_block_reproduces():
    rep = replicate.run(CFG, load_targets())
    e = rep["04Apr2014"]["errors"]
    assert all(e[c]["all_ok"] for c in ("call", "delta", "vega_ratio", "lower", "upper", "Pi"))


def test_stored_results():
    r = json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf-8"))
    assert r["prose"]["claims_total"] == len(r["claims"])
    assert set(r["application"]["registered"]) == set(r["snapshot"]["expiries"])
    for v in r["application"]["screened"].values():
        assert abs(v["mass"] - 1) < 0.01 and v["DF"] < 1


def test_readme_and_page_in_sync():
    out = subprocess.run([PY, str(ROOT / "tools" / "render.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout


def test_notebook_in_sync():
    out = subprocess.run([PY, str(ROOT / "tools" / "make_notebook.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout
