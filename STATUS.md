# Status

**State:** done.

**Tests:** `uv run pytest`: `23 passed`

**Demo:** `uv run warrantylag demo` (offline, about a second, writes `demo/index.html`)

| Criterion | Evidence |
|---|---|
| 1. Clean single quarters | `tests/test_facts.py`; largest gap to a filed year is 2.8%, in `study/results.json` |
| 2. No use of later quarters | `test_a_forecast_never_reads_the_future` |
| 3. Expected value, range and answer | `test_check_flags_the_fault_and_forecasts_the_next_quarter` |
| 4. Fault flagged, sales boom not | `test_planted_fault_is_flagged_and_a_sales_boom_is_not` |
| 5. Compared with simple forecasts | `study/results.json`, `test_saved_study_adds_up`, README tables |
| 6. Clear input errors | `test_bad_files_are_errors` |
| 7. Offline demo page | `test_demo_page_is_self_contained` |

## Known gaps

- The lead over a four-quarter average is not clear of chance on the test quarters.
- A 30% jump in one quarter is usually missed.
- Purchases and sales of businesses are flagged like faults.
- Sales in dollars stand in for units.
