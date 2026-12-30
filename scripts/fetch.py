"""Download the SEC company facts files into data/facts/. One request per company, one second apart."""

import gzip
import time
import urllib.request
from pathlib import Path

COMPANIES = {"0000730263": "Thor", "0000107687": "Winnebago", "0000763744": "LCI", "0000793952": "Harley-Davidson",
             "0000931015": "Polaris", "0001590976": "Malibu Boats", "0001638290": "MasterCraft", "0001687221": "REV Group",
             "0000014930": "Brunswick"}
folder = Path(__file__).resolve().parents[1] / "data/facts"
folder.mkdir(parents=True, exist_ok=True)
for cik, name in COMPANIES.items():
    path = folder / f"{cik}.json"
    if path.exists():
        continue
    request = urllib.request.Request(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
                                     headers={"User-Agent": "warrantylag-fetch/0.1", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        body = reply.read()
    path.write_bytes(gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)
    print(name, path.stat().st_size, "bytes")
    time.sleep(1)
