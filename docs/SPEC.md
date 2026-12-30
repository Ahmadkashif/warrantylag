# warrantylag: spec

**User.** An analyst or supplier who follows vehicle makers and wants to know when warranty repairs cost more than past sales explain.

**Core idea.** Repairs arrive some quarters after the sale. Expected payments are a rate times the weighted sales of the last eight quarters. A quarter far outside its own usual range is flagged.

## Acceptance criteria

1. Running totals in filings become single quarters. Restated totals are not mixed with old ones, unit mistakes are passed over, and four quarters match a filed yearly total to within 3%.
2. Each forecast uses only quarters before the one it forecasts.
3. Every quarter gets an expected value, a usual range and an answer: `usual`, `high` or `low`.
4. A planted jump in repair cost is flagged in the quarter it starts. A lasting rise in sales with the usual delayed rise in repairs is not.
5. On the last eight quarters of every maker, forecast error is compared with simple forecasts, and planted jumps with the same flag rule around a simple forecast.
6. Bad input files give a clear error.
7. The demo runs offline.

## Out of scope

- Saying why a quarter is unusual, or which product is behind it.
- Unit shipments, which the structured filings data does not carry in a common form.
- Judging whether a warranty reserve is large enough.
