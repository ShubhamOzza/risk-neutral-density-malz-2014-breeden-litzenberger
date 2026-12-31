"""Write reports/card.json, the portfolio card, from results.json.

The text comes from tokens. The thumbnail draws the stored 3-month SPY risk-neutral density against the lognormal
with the same at-the-money vol, with the 20%-fall line, so the card carries no typed number.

    python tools/make_card.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from render import load_context, render_text  # noqa: E402

DESC = ("Rebuilt Malz's New York Fed recipe for the Breeden-Litzenberger density (clamped spline on the smile, "
        "Black-Scholes, finite differences) and his Table 1 cell by cell: the 2014 block matches within "
        "{{results.prose.rep14_call_max_rel:.3%}}, and the 2008 block only with a dividend yield "
        "{{results.prose.rep08_q_gap:.2%}} below the printed one. On the SPY chain the 3-month density prices a "
        "{{results.prose.tail91:.1%}} chance of a 20% fall, {{results.prose.tail91_ratio:.1f}} times the historical rate. "
        "Raw quotes needed T-bill discounting and a stale-quote screen first. "
        "{{results.prose.claims_held}} of {{results.prose.claims_total}} pre-registered claims hold.")


def thumb(ctx: dict) -> str:
    t = ctx["results"]["thumb"]
    xs, ys, ln = t["ret"], t["pdf"], t["lognormal"]
    lo, hi = min(xs), max(xs)
    top = max(max(ys), max(ln))
    x = lambda v: 20 + (v - lo) / (hi - lo) * 280  # noqa: E731
    y = lambda d: 140 - max(d, 0) / top * 100  # noqa: E731
    path = lambda vals: " ".join(f"{'M' if i == 0 else 'L'}{x(a):.1f},{y(b):.1f}"  # noqa: E731
                                 for i, (a, b) in enumerate(zip(xs, vals)))
    area = path(ys) + f" L{x(hi):.1f},140 L{x(lo):.1f},140 Z"
    shock = ctx["config"]["application"]["tail_shock"]
    xs_ = x(shock)
    return ('<svg viewBox="0 0 320 160" preserveAspectRatio="none">'
            '<text x="160" y="16" font-family="IBM Plex Mono,monospace" font-size="8.5" fill="rgba(20,30,20,.45)" '
            'text-anchor="middle">SPY 3-MONTH RISK-NEUTRAL DENSITY</text>'
            f'<path d="{area}" fill="rgba(37,125,224,.18)" stroke="none"/>'
            f'<path d="{path(ln)}" fill="none" stroke="#9aa5b1" stroke-width="1.6" stroke-dasharray="4 3"/>'
            f'<path d="{path(ys)}" fill="none" stroke="#257de0" stroke-width="2"/>'
            '<line x1="20" y1="140" x2="300" y2="140" stroke="rgba(20,30,20,.3)" stroke-width="1"/>'
            f'<line x1="{xs_:.1f}" y1="40" x2="{xs_:.1f}" y2="140" stroke="#B5432F" stroke-width="2" stroke-dasharray="5 3"/>'
            f'<text x="{xs_ + 4:.1f}" y="50" font-family="IBM Plex Mono,monospace" font-size="8" fill="#B5432F">'
            '20% fall</text>'
            '<text x="296" y="34" font-family="IBM Plex Mono,monospace" font-size="7.5" fill="rgba(20,30,20,.55)" '
            'text-anchor="end">dashed: lognormal</text></svg>')


if __name__ == "__main__":
    ctx = load_context(ROOT)
    card = {"tag": "Replication",
            "title": "What Do Option Prices Say the Market Expects? Replicating Malz (2014) on Risk-Neutral Densities",
            "desc": render_text(DESC, ctx),
            "stack": ["Python", "SciPy", "yfinance", "FRED"],
            "page": "projects/risk-neutral-density-malz-2014-breeden-litzenberger.html",
            "thumb": thumb(ctx)}
    out = ROOT / "reports" / "card.json"
    out.write_text(json.dumps(card, indent=1, ensure_ascii=False), encoding="utf-8")
    print(out.relative_to(ROOT))
