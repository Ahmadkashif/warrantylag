# warrantylag

A vehicle maker's warranty bill follows its earlier sales by several quarters, so a bigger bill can mean more vehicles or worse ones. warrantylag works out what each quarter should have cost from the sales before it, and flags the quarters that break the pattern.

![Demo page: quarterly payments of a made-up maker against the expected range, with two flagged quarters after a planted fault](demo/screenshot.png)

## Quick start

```sh
uv run warrantylag demo                               # offline, writes demo/index.html
uv run warrantylag check examples/made-up-maker.csv   # judge your own file
```

The file needs `quarter` (end date), `payments` and `sales`, one row per quarter, at least 13 rows. To make one from a public company's filings:

```sh
uv run python scripts/fetch.py                        # nine makers, one request each
uv run warrantylag quarters data/facts/0000107687.json > winnebago.csv
```

## How it works

1. **Single quarters from filings.** Reports often give six, nine or twelve month totals. We subtract them, keep restated totals apart from old ones, and pass over numbers filed in thousands by mistake. Thor's April 2013 report has such numbers.
2. **Expected payments.** Payments are a rate times the weighted sales of the previous eight quarters. The rate follows recent quarters.
3. **Several settings, averaged.** 108 settings differ in how fast sales fade, how fast the rate moves, whether there is a season, and how closely payments follow sales. The eight with the best record so far for that maker are averaged. New makers start from a record shared across makers.
4. **Usual range.** The range comes from how far the maker's own past forecasts missed. A quarter is flagged when it falls outside a range that held about 95% of earlier quarters.

This is plain statistics on two columns. No language model is used.

## Measured results

Nine makers of motorhomes, boats, motorcycles, specialty vehicles and their parts, 2010 to 2026. The test is the last eight quarters of each, forecast one quarter ahead. The shared numbers come from the other eight makers' earlier quarters.

| Average miss | Test, 72 quarters | Earlier, 297 quarters |
|---|---|---|
| **warrantylag** | 11.0% | 13.8% |
| warrantylag without sales | 11.4% | 15.1% |
| average of last four quarters | 13.7% | 16.6% |
| last quarter | 12.7% | 16.6% |
| same quarter last year | 16.7% | 21.8% |
| fixed share of sales | 15.2% | 19.0% |

- **The lead over the four-quarter average is 2.7 points on the test, 95% interval -0.3 to 7.2.** That just includes zero, so nine makers over two years do not settle it. On the earlier quarters it is 2.8 points, 1.4 to 4.2, but the method was designed on those.
- **Sales add little.** The same method without sales misses by 11.4% on the test, a gap well inside chance.
- **It is not better everywhere.** The four-quarter average did better for Brunswick and Malibu Boats and tied for Harley-Davidson. MasterCraft and Thor supply most of the lead.
- **The usual range held 61 of 72 test quarters,** 85% against the 80% intended.

**Flags.** We raised each test quarter by a fixed amount and counted how many were flagged, using the same rule around both forecasts.

| Jump in one quarter | warrantylag | Around the four-quarter average |
|---|---|---|
| 30% | 10 of 72 | 3 of 72 |
| 50% | 39 of 72 | 16 of 72 |
| 100% | 72 of 72 | 63 of 72 |

Without a jump, warrantylag flagged none of the 72 and the simple rule flagged 1. So a 30% jump is usually missed. It takes roughly 50% to have an even chance.

**Flags in real filings.** Among the 297 earlier quarters it flagged 11. They are listed in `study/results.json`.

- Some follow purchases of other companies. Thor's first quarter after July 2016 is one, and its filings show $89.6 million of warranty reserves added by acquisition in the year before.
- Brunswick's last quarter of 2016 is a data effect. The yearly total was restated after a business left it, and the nine-month total was not.
- Polaris was flagged for three quarters in a row in 2016. We have not checked the cause.

To repeat the study, after fetching: `uv run warrantylag study` (about 20 seconds).

## Limits

- Sales in dollars stand in for units. Price rises and products without warranty blur the link.
- Buying or selling a business breaks the pattern, and the tool cannot tell that from a fault.
- A lasting problem is flagged for a quarter or two. After that the rate has moved and it looks usual.
- Figures are the restated ones where a company restated them, so past forecasts here are not exactly what someone could have made at the time.
- For the earlier quarters, the shared starting record includes other makers' later quarters. The test quarters do not have this problem.
- A flag is a reason to read the filing. It is not a finding about a product or a company, and this is not investment advice.

## Data

Company facts from the US Securities and Exchange Commission. The raw files are not in this repo. The made-up maker is synthetic. See [DATA_LICENSES.md](DATA_LICENSES.md).

## Licence

MIT, for the code.
