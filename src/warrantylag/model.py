"""Expected payments for the next quarter from sales in earlier quarters.

One setting of the model says: payments = rate x (weighted sales of the last eight
quarters) ^ power x season. The rate follows recent quarters. Several settings
are scored on quarters that have already passed and the best eight are averaged.
"""

import itertools
import json
import math
from functools import lru_cache
from pathlib import Path

LAGS = 8          # quarters of earlier sales
FIRST = LAGS + 5  # quarters needed before the first forecast
BEST = 8          # settings that are averaged
TRUST = 8         # the shared starting point counts as this many quarters
GRID = [dict(zip(("lag", "memory", "season", "power"), g)) for g in itertools.product(
    (1, 3, 50),        # how slowly older sales fade, in quarters (50 is almost flat)
    (1, 2, 4),         # half-life of the payment rate, in quarters
    (None, 1, 4),      # season off, or on with more or less shrinking
    (0, 0.5, 0.75, 1)  # 0 ignores sales, 1 moves in step with sales
)]


def exposure(sales: list[float], t: int, lag: float) -> float:
    """Weighted mean of sales in the quarters before t. Quarter t itself is not used."""
    weights = [math.exp(-k / lag) for k in range(LAGS)]
    return sum(w * sales[t - 1 - k] for k, w in enumerate(weights)) / sum(weights)


def one(paid: list[float], sales: list[float], t: int, lag, memory, season, power) -> float:
    """Forecast for quarter t with one setting. Reads only quarters before t."""
    rate = {i: math.log(paid[i] / exposure(sales, i, lag) ** power) for i in range(LAGS, t)}
    part = [0.0] * 4
    if season is not None:
        gaps = [[], [], [], []]
        for i in rate:
            if i - 2 in rate and i + 2 in rate:
                year = (rate[i - 2] / 2 + rate[i - 1] + rate[i] + rate[i + 1] + rate[i + 2] / 2) / 4
                gaps[i % 4].append(rate[i] - year)
        part = [sum(g) / (len(g) + season) for g in gaps]
    top = bottom = 0.0
    for i, r in rate.items():
        w = 0.5 ** ((t - 1 - i) / memory)
        top += w * (r - part[i % 4])
        bottom += w
    return math.exp(top / bottom + part[t % 4]) * exposure(sales, t, lag) ** power


def all_settings(paid, sales, t) -> list[float]:
    return [one(paid, sales, t, **g) for g in GRID]


def losses(paid, sales, stop) -> list[list[float]]:
    """Absolute log error of every setting, for each quarter from FIRST up to stop."""
    return [[abs(math.log(f / paid[t])) for f in all_settings(paid, sales, t)] for t in range(FIRST, stop)]


@lru_cache
def shared() -> dict:
    """Average loss of each setting and usual error size over many makers. Written by the study."""
    return json.loads((Path(__file__).parent / "shared.json").read_text())


def run(paid: list[float], sales: list[float], prior: dict | None = None, upto: int | None = None) -> list[dict]:
    """Forecast every quarter from FIRST to the one after the last, each from its own past only."""
    prior = prior or shared()
    upto = len(paid) if upto is None else upto
    seen = [TRUST * x for x in prior["loss"]]
    square, count, out = TRUST * prior["spread"] ** 2, TRUST, []
    for t in range(FIRST, upto + 1):
        guesses = all_settings(paid, sales, t)
        best = sorted(range(len(GRID)), key=seen.__getitem__)[:BEST]
        guess = math.exp(sum(math.log(guesses[i]) for i in best) / BEST)
        spread = math.sqrt(square / count)
        out.append({"t": t, "expected": guess, "spread": spread, "settings": [GRID[i] for i in best]})
        if t < len(paid):
            for i, g in enumerate(guesses):
                seen[i] += abs(math.log(g / paid[t]))
            square += math.log(paid[t] / guess) ** 2
            count += 1
    return out


def band(expected: float, spread: float, width: float) -> tuple[float, float]:
    return expected * math.exp(-width * spread), expected * math.exp(width * spread)


def judge(paid: float, expected: float, spread: float, width: float) -> str:
    low, high = band(expected, spread, width)
    return "high" if paid > high else "low" if paid < low else "usual"
