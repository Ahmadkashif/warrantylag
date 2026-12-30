"""Walk forward through real filings and compare with simple forecasts.

The last eight quarters of every maker are the test. All shared numbers (which
settings start out trusted, the usual error, the band widths) come from the
quarters before them, and never from the maker being tested.
"""

import json
import math
import multiprocessing as mp
import random
from pathlib import Path

from .facts import quarters, year_check
from .model import FIRST, GRID, judge, losses, run

HOLD = 8
START = FIRST + 3  # leave a few quarters to learn from before scoring


def load(folder: Path) -> dict[str, list[dict]]:
    out = {}
    for path in sorted(folder.glob("*.json")):
        document = json.loads(path.read_text())
        rows = quarters(document)
        worst = max((abs(gap) for _, gap in year_check(document, rows)), default=0)
        out[document["entityName"]] = {"paid": [r["payments"] for r in rows], "sales": [r["sales"] for r in rows],
                                       "ends": [r["quarter"] for r in rows], "year_gap": round(worst, 4)}
    return out


def four_quarter_average(paid, sales, t):
    return sum(paid[t - 4:t]) / 4


def last_quarter(paid, sales, t):
    return paid[t - 1]


def same_quarter_last_year(paid, sales, t):
    return paid[t - 4]


def share_of_sales(paid, sales, t):
    """The last year's payments per dollar of sales one quarter earlier, times last quarter's sales."""
    return sum(paid[t - 4:t]) / sum(sales[t - 5:t - 1]) * sales[t - 1]


BASELINES = {"average of last four quarters": four_quarter_average, "last quarter": last_quarter,
             "same quarter last year": same_quarter_last_year, "fixed share of sales": share_of_sales}


def quantile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, math.ceil(q * (len(values) + 1)) - 1)]


def learn(tables: dict[str, list[list[float]]], histories: dict) -> dict:
    """Shared starting point from the early quarters of the given makers."""
    names = list(tables)
    average = [sum(row[i] for n in names for row in tables[n]) / sum(len(tables[n]) for n in names) for i in range(len(GRID))]
    prior = {"loss": [round(x, 5) for x in average], "spread": 0.2}
    for _ in range(3):  # the usual error depends on the forecasts, which hardly depend on it
        errors = [(math.log(histories[n]["paid"][f["t"]] / f["expected"]), f["spread"])
                  for n in names for f in run(histories[n]["paid"], histories[n]["sales"], prior, len(histories[n]["paid"]) - HOLD - 1)]
        prior["spread"] = round(math.sqrt(sum(e * e for e, _ in errors) / len(errors)), 5)
    z = [abs(e) / s for e, s in errors]
    return prior | {"band80": round(quantile(z, 0.80), 4), "band95": round(quantile(z, 0.95), 4)}


def simple_bands(histories, names, fn):
    """The same band recipe around a simple forecast, for a fair comparison of flags."""
    logs = {n: [math.log(h["paid"][t] / fn(h["paid"], h["sales"], t)) for t in range(FIRST, len(h["paid"]))] for n, h in histories.items()}
    early = [e for n in names for e in logs[n][:len(logs[n]) - HOLD]]
    base = math.sqrt(sum(e * e for e in early) / len(early))

    def spread(n, i):
        return math.sqrt((8 * base ** 2 + sum(e * e for e in logs[n][:i])) / (8 + i))
    z = [abs(logs[n][i]) / spread(n, i) for n in names for i in range(len(logs[n]) - HOLD)]
    return spread, quantile(z, 0.80), quantile(z, 0.95)


def interval(per_maker: list[tuple[float, int]], draws=4000):
    """95% interval of a mean difference, resampling makers."""
    rng, got = random.Random(33), []
    for _ in range(draws):
        pick = rng.choices(per_maker, k=len(per_maker))
        got.append(sum(s for s, _ in pick) / sum(n for _, n in pick))
    got.sort()
    return [round(got[int(0.025 * draws)], 4), round(got[int(0.975 * draws)], 4)]


def _table(h):
    return losses(h["paid"], h["sales"], len(h["paid"]) - HOLD)


def _score(job) -> list[tuple[bool, dict]]:
    """All forecasts for one maker, with a starting point learned from the other makers."""
    name, data, tables, jumps = job
    h, out, others = data[name], [], [n for n in data if n != name]
    prior = learn({n: tables[n] for n in others}, data)
    paid, sales = h["paid"], h["sales"]
    flat = [i for i, g in enumerate(GRID) if g["power"] == 0]
    no_sales = {f["t"]: f for f in run(paid, sales, prior | {"loss": [x if i in flat else 9 for i, x in enumerate(prior["loss"])]})}
    spread, simple80, simple95 = simple_bands(data, others, four_quarter_average)
    for f in run(paid, sales, prior):
        t = f["t"]
        if not START <= t < len(paid):
            continue
        guess = {"warrantylag": f["expected"], "warrantylag without sales": no_sales[t]["expected"]}
        guess |= {k: fn(paid, sales, t) for k, fn in BASELINES.items()}
        row = {"maker": name, "quarter": h["ends"][t], "paid": paid[t], "guess": guess, "spread": f["spread"],
               "in80": judge(paid[t], f["expected"], f["spread"], prior["band80"]) == "usual",
               "flag": judge(paid[t], f["expected"], f["spread"], prior["band95"]),
               "low": f["expected"] * math.exp(-prior["band80"] * f["spread"]),
               "high": f["expected"] * math.exp(prior["band80"] * f["spread"]),
               "simple_flag": judge(paid[t], guess["average of last four quarters"], spread(name, t - FIRST), simple95),
               "planted": [judge(paid[t] * j, f["expected"], f["spread"], prior["band95"]) == "high" for j in jumps],
               "simple_planted": [judge(paid[t] * j, guess["average of last four quarters"], spread(name, t - FIRST), simple95) == "high" for j in jumps]}
        out.append((t >= len(paid) - HOLD, row))
    return out


def evaluate(folder: Path, jumps: tuple = (1.3, 1.5, 2.0), workers: int = 6) -> tuple[dict, dict]:
    data = load(folder)
    with mp.get_context("fork").Pool(workers) as pool:
        tables = dict(zip(data, pool.map(_table, data.values(), chunksize=1)))
        scored = [x for part in pool.map(_score, [(n, data, tables, jumps) for n in data], chunksize=1) for x in part]
        everyone = pool.apply(learn, (tables, data))
    rows, early = [r for test, r in scored if test], [r for test, r in scored if not test]
    makers = [{"maker": n, "quarters": len(h["paid"]), "first": h["ends"][0], "last": h["ends"][-1],
               "largest_gap_to_filed_year": h["year_gap"]} for n, h in data.items()]

    def error(some, method):
        return round(sum(abs(r["guess"][method] / r["paid"] - 1) for r in some) / len(some), 4)
    methods = list(rows[0]["guess"])
    simple = "average of last four quarters"

    def lead(some, other):
        per = []
        for n in data:
            mine = [r for r in some if r["maker"] == n]
            per.append((sum(abs(r["guess"][other] / r["paid"] - 1) - abs(r["guess"]["warrantylag"] / r["paid"] - 1) for r in mine), len(mine)))
        return {"mean": round(sum(s for s, _ in per) / sum(n for _, n in per), 4), "interval": interval(per)}
    result = {
        "makers": makers, "test_quarters": len(rows), "early_quarters": len(early),
        "error": {m: error(rows, m) for m in methods}, "error_early": {m: error(early, m) for m in methods},
        "lead_over": {m: lead(rows, m) for m in (simple, "last quarter", "warrantylag without sales")},
        "lead_over_early": {m: lead(early, m) for m in (simple, "last quarter", "warrantylag without sales")},
        "error_by_maker": {n: {m: error([r for r in rows if r["maker"] == n], m) for m in ("warrantylag", simple)} for n in data},
        "inside_80_band": sum(r["in80"] for r in rows),
        "flags": {"real": sum(r["flag"] != "usual" for r in rows), "real_simple": sum(r["simple_flag"] != "usual" for r in rows),
                  "planted": [{"jump": j, "caught": sum(r["planted"][k] for r in rows), "caught_simple": sum(r["simple_planted"][k] for r in rows)}
                              for k, j in enumerate(jumps)],
                  "without_jump_high": sum(r["flag"] == "high" for r in rows), "without_jump_high_simple": sum(r["simple_flag"] == "high" for r in rows)},
        "flagged_quarters": [{k: r[k] for k in ("maker", "quarter", "flag")} | {"times_expected": round(r["paid"] / r["guess"]["warrantylag"], 2)}
                             for r in early + rows if r["flag"] != "usual"],
        "test_rows": [{"maker": r["maker"], "quarter": r["quarter"], "paid": round(r["paid"] / 1e6, 2), "expected": round(r["guess"]["warrantylag"] / 1e6, 2),
                       "low": round(r["low"] / 1e6, 2), "high": round(r["high"] / 1e6, 2), "average": round(r["guess"][simple] / 1e6, 2), "flag": r["flag"]} for r in rows]}
    return result, everyone
