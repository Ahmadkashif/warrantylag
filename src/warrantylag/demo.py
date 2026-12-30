"""Offline demo: a made-up maker with a planted fault, then the saved study."""

import json
import math
import random
from pathlib import Path

from . import cli

ROOT = Path(__file__).resolve().parents[2]
FAULT = 34  # quarter where repairs start to cost more


def made_up(seed: int = 7) -> list[dict]:
    """Sales with a boom and a slump. Payments follow units sold one to six quarters before,
    which is not the shape the model assumes, and rise by 45% from the fault on."""
    rng, sales, rows = random.Random(seed), [], []
    share = [0.10, 0.22, 0.26, 0.20, 0.13, 0.09]
    for q in range(48):
        cycle = 1 + 0.35 * math.sin((q - 14) / 5.5)
        sales.append(400e6 * cycle * (1.12, 1.04, 0.94, 0.90)[q % 4] * math.exp(rng.gauss(0, 0.04)))
        if q >= 6:
            i = q - 6
            cost = 0.012 * sum(w * sales[q - 1 - k] for k, w in enumerate(share)) * math.exp(rng.gauss(0, 0.05))
            year, quarter = 2014 + i // 4, i % 4
            rows.append({"quarter": f"{year}-{('03-31', '06-30', '09-30', '12-31')[quarter]}",
                         "payments": round(cost * (1.45 if i >= FAULT else 1)), "sales": round(sales[q])})
    return rows


def write(out: Path) -> None:
    rows = made_up()
    judged = cli.check(rows)
    study = json.loads((ROOT / "study/results.json").read_text())
    page = (Path(__file__).parent / "page.html").read_text()
    data = {"rows": rows, "judged": judged, "fault": rows[FAULT]["quarter"], "study": study}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/")))
    print("A made-up maker. A fault that adds 45% to repairs is planted from", rows[FAULT]["quarter"])
    for r in judged[-10:]:
        if "paid" in r:
            print(f"  {r['quarter']}  paid {r['paid'] / 1e6:5.2f}m  expected {r['expected'] / 1e6:5.2f}m  {r['answer']}")
    print(f"  next quarter: {judged[-1]['expected'] / 1e6:.2f}m, usually {judged[-1]['low'] / 1e6:.2f}m to {judged[-1]['high'] / 1e6:.2f}m")
    e = study["error"]
    print(f"\nSaved study, {study['test_quarters']} real quarters from {len(study['makers'])} makers, average miss:")
    for name, value in e.items():
        print(f"  {name}: {value:.1%}")
    print("\nwrote", out)
