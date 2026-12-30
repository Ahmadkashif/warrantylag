import json
import re
from pathlib import Path

import pytest

from warrantylag.cli import main
from warrantylag.demo import FAULT, made_up

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/made-up-maker.csv"


def test_check_flags_the_fault_and_forecasts_the_next_quarter(capsys):
    assert main(["check", str(EXAMPLE), "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["quarter"] for r in rows if r.get("answer") == "high"][0] == made_up()[FAULT]["quarter"]
    assert rows[-1]["quarter"] == "next" and rows[-1]["low"] < rows[-1]["expected"] < rows[-1]["high"]


HEAD = "quarter,payments,sales\n"


@pytest.mark.parametrize("text, message", [
    ("quarter,payments\n", "missing column sales"), (HEAD + "soon,1,2\n", "need a date"), (HEAD + "2020-03-31,0,2\n", "above zero"),
    (HEAD + "2020-03-31,nan,2\n", "above zero"), (HEAD + "2020-03-31,1,2\n2020-12-31,1,2\n", "none missing"),
    (HEAD + "2020-03-31,1,2\n", "at least 13 quarters")])
def test_bad_files_are_errors(text, message, tmp_path, capsys):
    path = tmp_path / "bad.csv"
    path.write_text(text)
    assert main(["check", str(path)]) == 2
    assert message in capsys.readouterr().err


def test_study_without_data_says_what_to_do(tmp_path, capsys):
    assert main(["study", "--data", str(tmp_path)]) == 2
    assert "scripts/fetch.py" in capsys.readouterr().err


def test_saved_study_adds_up():
    s = json.loads((ROOT / "study/results.json").read_text())
    rows = s["test_rows"]
    assert len(rows) == s["test_quarters"] == 8 * len(s["makers"])
    miss = sum(abs(r["expected"] / r["paid"] - 1) for r in rows) / len(rows)
    assert miss == pytest.approx(s["error"]["warrantylag"], abs=0.002)
    assert sum(r["low"] <= r["paid"] <= r["high"] for r in rows) == pytest.approx(s["inside_80_band"], abs=1)
    assert max(m["largest_gap_to_filed_year"] for m in s["makers"]) < 0.03


def test_demo_page_is_self_contained(tmp_path):
    page = tmp_path / "index.html"
    assert main(["demo", "--out", str(page)]) == 0
    text = page.read_text()
    assert not re.search(r"(src|href)=|https?://", text)
    assert "/*DATA*/null" not in text and "Made-up maker" in text
