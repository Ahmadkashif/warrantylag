import math
import random

import pytest

from warrantylag.demo import FAULT, made_up
from warrantylag.model import FIRST, GRID, LAGS, all_settings, band, exposure, judge, one, run, shared


def history(n=40, seed=3):
    rng = random.Random(seed)
    sales = [100 * math.exp(rng.gauss(0, 0.3)) for _ in range(n)]
    paid = [1.0] * LAGS + [0.02 * exposure(sales, t, 3) for t in range(LAGS, n)]
    return paid, sales


def test_exact_lag_pattern_is_recovered():
    paid, sales = history()
    assert one(paid, sales, 39, lag=3, memory=2, season=None, power=1) == pytest.approx(paid[39])


def test_season_is_learned():
    sales = [100.0] * 40
    paid = [2 * (1.3, 1, 0.8, 1)[t % 4] for t in range(40)]
    on = one(paid[:36], sales[:36], 36, 50, 2, 1, 1)
    off = one(paid[:36], sales[:36], 36, 50, 2, None, 1)
    assert abs(on - 2.6) < abs(off - 2.6) / 3


def test_a_forecast_never_reads_the_future():
    rows = made_up()
    paid, sales = [r["payments"] for r in rows], [r["sales"] for r in rows]
    before = run(paid, sales)
    t = 25
    changed = run(paid[:t] + [p * 9 for p in paid[t:]], sales[:t] + [s * 5 for s in sales[t:]])
    for a, b in zip(before, changed):
        if a["t"] <= t:
            assert a["expected"] == b["expected"] and a["spread"] == b["spread"]
    assert before[t + 2 - FIRST]["expected"] != changed[t + 2 - FIRST]["expected"]


def test_scale_does_not_matter():
    rows = made_up()
    paid, sales = [r["payments"] for r in rows], [r["sales"] for r in rows]
    a, b = run(paid, sales)[-1], run([p / 1000 for p in paid], [s / 1e6 for s in sales])[-1]
    assert b["expected"] * 1000 == pytest.approx(a["expected"])


def test_planted_fault_is_flagged_and_a_sales_boom_is_not():
    rows = made_up()
    wide = shared()["band95"]
    paid, sales = [r["payments"] for r in rows], [r["sales"] for r in rows]
    answers = {f["t"]: judge(paid[f["t"]], f["expected"], f["spread"], wide) for f in run(paid, sales) if f["t"] < len(paid)}
    assert answers[FAULT] == "high"
    assert all(answers[t] == "usual" for t in answers if t < FAULT)
    # Sales double for good and payments follow with the usual delay.
    rng = random.Random(5)
    sales = [100 * (2 if t >= 24 else 1) * math.exp(rng.gauss(0, 0.03)) for t in range(40)]
    paid = [sum(sales[max(0, t - 1 - k)] for k in range(8)) / 8 * 0.02 * math.exp(rng.gauss(0, 0.03)) for t in range(40)]
    assert all(judge(paid[f["t"]], f["expected"], f["spread"], wide) == "usual" for f in run(paid, sales) if f["t"] < 40)


def test_band_and_shared_numbers():
    assert band(10, 0.1, 0) == (10, 10)
    assert judge(20, 10, 0.1, 2) == "high" and judge(5, 10, 0.1, 2) == "low" and judge(10.5, 10, 0.1, 2) == "usual"
    assert len(shared()["loss"]) == len(GRID) and shared()["band95"] > shared()["band80"] > 0
    paid, sales = history()
    assert len(all_settings(paid, sales, 20)) == len(GRID)
