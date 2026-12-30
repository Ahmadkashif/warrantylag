"""Turn a company's SEC facts file into single quarters of payments and sales.

Filings give warranty payments for three months in some reports and for six, nine
or twelve months in others. A single quarter is often the difference between two
running totals. Later filings can restate a total, for example after a business
is sold, so both totals in a difference must be on the same basis. We take the
most recently filed value of the shorter period, and the version of the longer
one that was filed next after it.
"""

from datetime import date

PAYMENTS = ["StandardProductWarrantyAccrualPayments", "ProductWarrantyAccrualPayments",
            "StandardAndExtendedProductWarrantyAccrualDecreaseForPayments"]
SALES = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "SalesRevenueGoodsNet"]


def _days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def _clean(versions: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Versions of one number by filing date, without ones filed in thousands by mistake.

    At least one real filing gives 48,900 where the year before it said 48,900,000.
    """
    top = max(v for _, v in versions)
    return sorted((filed, v) for filed, v in versions if v * 100 > top or not top)


def single_quarters(records: list[dict]) -> dict[str, float]:
    """Quarter end -> value, from records with start, end, val and filed."""
    versions = {}
    for r in records:
        if "start" in r:
            versions.setdefault((r["start"], r["end"]), []).append((r["filed"], abs(r["val"])))
    versions = {period: _clean(v) for period, v in versions.items()}
    out = {end: v[-1][1] for (start, end), v in versions.items() if 80 <= _days(start, end) <= 100}
    for (start, end), totals in versions.items():
        if end in out or _days(start, end) < 150:
            continue
        for (start2, end2), parts in versions.items():
            if abs(_days(start, start2)) <= 3 and 80 <= _days(end2, end) <= 100:
                filed, part = parts[-1]
                total = next((v for when, v in totals if when >= filed), totals[-1][1])
                out[end] = total - part
                break
    return out


def join_tags(facts: dict, tags: list[str]) -> dict[str, float]:
    """One series from several tags. The tag that covers most quarters wins; others fill gaps."""
    found = [single_quarters(facts[t]["units"].get("USD", [])) for t in tags if t in facts]
    out = {}
    for series in sorted(found, key=len, reverse=True):
        for end, value in series.items():
            if all(abs(_days(e, end)) > 45 for e in out):
                out[end] = value
    return dict(sorted(out.items()))


def quarters(document: dict) -> list[dict]:
    """The longest unbroken recent run of quarters that have both payments and sales."""
    facts = document["facts"]["us-gaap"]
    paid, sales = join_tags(facts, PAYMENTS), join_tags(facts, SALES)
    rows = []
    for end, value in paid.items():
        match = min(sales, key=lambda e: abs(_days(e, end)), default=None)
        if match is None or abs(_days(match, end)) > 10 or value <= 0 or sales[match] <= 0:
            rows = []
            continue
        if rows and _days(rows[-1]["quarter"], end) > 105:
            rows = []
        rows.append({"quarter": end, "payments": value, "sales": sales[match]})
    return rows


def year_check(document: dict, rows: list[dict]) -> list[tuple[str, float]]:
    """For each fiscal year, how far four single quarters are from the closest filed yearly total."""
    facts = document["facts"]["us-gaap"]
    versions = {}
    for tag in PAYMENTS:
        for r in facts.get(tag, {}).get("units", {}).get("USD", []):
            if "start" in r and 355 <= _days(r["start"], r["end"]) <= 375:
                versions.setdefault(r["end"], []).append((r["filed"], abs(r["val"])))
    ends = [r["quarter"] for r in rows]
    out = []
    for end, totals in sorted(versions.items()):
        if end in ends and ends.index(end) >= 3:
            i = ends.index(end)
            four = sum(r["payments"] for r in rows[i - 3:i + 1])
            out.append((end, min((four / v - 1 for _, v in _clean(totals)), key=abs)))
    return out
