import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

from . import demo, facts
from .model import FIRST, band, judge, run, shared


def read_rows(path: Path) -> list[dict]:
    """Quarter end, payments and sales, oldest first."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for need in ("quarter", "payments", "sales"):
            if need not in (reader.fieldnames or []):
                raise ValueError(f"{path}: missing column {need}")
        rows = []
        for n, r in enumerate(reader, 2):
            try:
                row = {"quarter": date.fromisoformat(r["quarter"]).isoformat(), "payments": float(r["payments"]), "sales": float(r["sales"])}
            except (TypeError, ValueError):
                raise ValueError(f"{path} line {n}: need a date like 2026-03-31 and two numbers") from None
            if not (0 < row["payments"] < float("inf") and 0 < row["sales"] < float("inf")):
                raise ValueError(f"{path} line {n}: payments and sales must be above zero")
            if rows and not 80 <= facts._days(rows[-1]["quarter"], row["quarter"]) <= 105:
                raise ValueError(f"{path} line {n}: quarters must follow each other with none missing")
            rows.append(row)
    if len(rows) < FIRST:
        raise ValueError(f"{path}: need at least {FIRST} quarters, found {len(rows)}")
    return rows


def check(rows: list[dict]) -> list[dict]:
    """Every quarter that can be judged, then the forecast for the next one."""
    prior, out = shared(), []
    paid = [r["payments"] for r in rows]
    for f in run(paid, [r["sales"] for r in rows]):
        t, (low, high) = f["t"], band(f["expected"], f["spread"], prior["band80"])
        row = {"quarter": rows[t]["quarter"] if t < len(rows) else "next", "expected": f["expected"], "low": low, "high": high}
        if t < len(rows):
            row |= {"paid": paid[t], "answer": judge(paid[t], f["expected"], f["spread"], prior["band95"])}
        out.append(row)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="warrantylag", description="Expected warranty payments from earlier sales.")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="judge past quarters and forecast the next one")
    c.add_argument("file", type=Path, help="CSV with quarter, payments, sales")
    c.add_argument("--json", action="store_true")
    q = sub.add_parser("quarters", help="turn an SEC company facts file into that CSV")
    q.add_argument("file", type=Path)
    s = sub.add_parser("study", help="rerun the comparison on data/facts")
    s.add_argument("--data", type=Path, default=Path("data/facts"))
    d = sub.add_parser("demo", help="offline demo, writes a page")
    d.add_argument("--out", type=Path, default=Path("demo/index.html"))
    args = p.parse_args(argv)
    try:
        if args.command == "check":
            result = check(read_rows(args.file))
            if args.json:
                print(json.dumps(result, indent=1))
                return 0
            print("quarter           paid    expected   usual range (4 in 5)   answer")
            for r in result:
                paid = f"{r['paid']:>11,.0f}" if "paid" in r else " " * 11
                print(f"{r['quarter']:<10} {paid} {r['expected']:>11,.0f}   {r['low']:,.0f} to {r['high']:,.0f}   {r.get('answer', 'forecast')}")
        elif args.command == "quarters":
            out = csv.writer(sys.stdout, lineterminator="\n")
            out.writerow(["quarter", "payments", "sales"])
            for r in facts.quarters(json.loads(args.file.read_text())):
                out.writerow([r["quarter"], f"{r['payments']:.0f}", f"{r['sales']:.0f}"])
        elif args.command == "study":
            from .study import evaluate
            if not list(args.data.glob("*.json")):
                raise ValueError(f"no files in {args.data}; run scripts/fetch.py first")
            result, prior = evaluate(args.data)
            Path("study").mkdir(exist_ok=True)
            Path("study/results.json").write_text(json.dumps(result, indent=1) + "\n")
            (Path(__file__).parent / "shared.json").write_text(json.dumps(prior) + "\n")
            print(json.dumps({k: result[k] for k in ("error", "lead_over", "inside_80_band", "test_quarters", "flags")}, indent=1))
        else:
            demo.write(args.out)
    except (ValueError, OSError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0
