import pytest

from warrantylag.facts import join_tags, quarters, single_quarters, year_check


def r(start, end, val, filed):
    return {"start": start, "end": end, "val": val, "filed": filed}


YEAR = [r("2020-01-01", "2020-03-31", 10, "2020-05-01"), r("2020-01-01", "2020-06-30", 24, "2020-08-01"),
        r("2020-01-01", "2020-09-30", 39, "2020-11-01"), r("2020-01-01", "2020-12-31", 60, "2021-02-20")]


def test_running_totals_become_single_quarters():
    assert single_quarters(YEAR) == {"2020-03-31": 10, "2020-06-30": 14, "2020-09-30": 15, "2020-12-31": 21}


def test_a_filed_quarter_beats_a_difference():
    assert single_quarters(YEAR + [r("2020-04-01", "2020-06-30", 15, "2020-08-01")])["2020-06-30"] == 15


def test_a_number_filed_in_thousands_by_mistake_is_passed_over():
    rows = YEAR + [r("2020-01-01", "2020-03-31", 0.01, "2021-05-01")]
    assert single_quarters(rows)["2020-03-31"] == 10


def test_restated_totals_are_not_mixed_with_old_ones():
    # The nine-month total is restated from 39 to 30 after a business is sold. The yearly total of 51
    # filed after that belongs with it, and 60 does not.
    rows = YEAR + [r("2020-01-01", "2020-09-30", 30, "2021-11-01"), r("2020-01-01", "2020-12-31", 51, "2022-02-20")]
    assert single_quarters(rows)["2020-12-31"] == 21


def test_fiscal_years_and_53_week_years():
    rows = [r("2022-08-28", "2022-11-26", 5, "2022-12-20"), r("2022-08-28", "2023-02-25", 11, "2023-03-20"),
            r("2023-02-26", "2023-06-03", 9, "2023-06-20")]
    assert single_quarters(rows) == {"2022-11-26": 5, "2023-02-25": 6, "2023-06-03": 9}


def test_payments_and_sales_are_joined_and_a_gap_restarts_the_run():
    def series(tag, ends):
        return {tag: {"units": {"USD": [r(s, e, 7, e) for s, e in ends]}}}
    q = [("2019-01-01", "2019-03-31"), ("2019-07-01", "2019-09-30"), ("2019-10-01", "2019-12-31")]
    document = {"facts": {"us-gaap": series("ProductWarrantyAccrualPayments", q) | series("Revenues", q)}}
    assert [x["quarter"] for x in quarters(document)] == ["2019-09-30", "2019-12-31"]
    assert join_tags({}, ["Revenues"]) == {}


def test_year_check_reports_the_gap():
    tag = "StandardProductWarrantyAccrualPayments"
    document = {"facts": {"us-gaap": {tag: {"units": {"USD": YEAR + [r("2020-04-01", "2020-06-30", 20, "2020-08-01")]}}}}}
    rows = [{"quarter": e, "payments": v} for e, v in sorted(single_quarters(document["facts"]["us-gaap"][tag]["units"]["USD"]).items())]
    assert year_check(document, rows) == [("2020-12-31", pytest.approx(0.1))]
