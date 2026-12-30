# Data sources and licences

## Company facts from SEC filings

- **Source:** US Securities and Exchange Commission, company facts API, `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`. Described at https://www.sec.gov/search-filings/edgar-application-programming-interfaces.
- **Companies:** Thor Industries, Winnebago Industries, LCI Industries, Harley-Davidson, Polaris, Malibu Boats, MasterCraft Boat Holdings, REV Group, Brunswick.
- **Fetched:** 2026-12-30 (Thor) and 2026-12-31 (the rest), one request per company, one second apart.
- **Terms:** "Information presented on sec.gov is considered public information and may be copied or further distributed by users of the web site without the SEC's permission. Please consider appropriate citation to the SEC as the source." Read at https://www.sec.gov/about/privacy-information on 2026-12-31.
- **In the repo:** no filing data files. `study/results.json` holds the study totals and, for the last eight quarters of each company, the quarterly payments we derived beside our forecasts. `src/warrantylag/shared.json` holds averages over all companies.

## Made-up maker

`examples/made-up-maker.csv` is synthetic, from the seeded generator in `src/warrantylag/demo.py`. It is not a real company. MIT licence, like the code.

The MIT licence covers our code only, not the filings.
