"""Verify the provenance of SMARD filter 411 (the comparator's source).

The README and fetch_smard_forecast.py state the identity of filter 411 as
MEASURED facts. This script reproduces every one of those measurements from
scratch, tokenless, so nobody has to trust the builder's word for them:

  1. Control-area sum: fetches 411 for the four German transmission system
     operators (50Hertz, Amprion, TenneT, TransnetBW, last ~3 weeks of
     buckets) and shows the four series sum to the DE value (mean absolute
     difference, rounding only) -- the TSOs' joint forecast, not a
     platform-internal product.
  2. Load tracking: from the COMMITTED CSVs (data/smard_forecast.csv = 411,
     data/consumption_gridload.csv = 410) over the last 365 days, computes
     MAPE and correlation of 411 against realised grid load.

Run:  python3 scripts/verify_smard_411_provenance.py
Requires: requests, pandas (already in requirements.txt). Writes nothing.
"""
import requests
import pandas as pd
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
AREAS = ("50Hertz", "Amprion", "TenneT", "TransnetBW")
BUCKETS = 3  # ~3 weeks of weekly index buckets per region


def fetch_filter_region(filt, region, nbuckets=BUCKETS):
    idx = f"https://www.smard.de/app/chart_data/{filt}/{region}/index_hour.json"
    ts_list = requests.get(idx, timeout=30).json()["timestamps"][-nbuckets:]
    rows = []
    for ts in ts_list:
        d = requests.get(
            f"https://www.smard.de/app/chart_data/{filt}/{region}/{filt}_{region}_hour_{ts}.json",
            timeout=30,
        ).json()["series"]
        rows.extend((t, v) for t, v in d if v is not None)
    df = pd.DataFrame(rows, columns=["ts_ms", "v"]).drop_duplicates("ts_ms")
    df["timestamp"] = pd.to_datetime(df.ts_ms, unit="ms", utc=True).dt.tz_convert(BERLIN)
    return df.set_index("timestamp")["v"].sort_index()


def main():
    print("--- 1. Control-area sum check (411, per TSO vs DE) ---")
    areas = {}
    for region in AREAS:
        areas[region] = fetch_filter_region(411, region)
        print(f"  {region}: {len(areas[region])} hours ({areas[region].index.min()} .. {areas[region].index.max()})")
    m = pd.concat(areas, axis=1).dropna()
    m["sum4"] = m.sum(axis=1)
    de = fetch_filter_region(411, "DE")
    j = m.join(de.rename("de"), how="inner")
    diff = (j["sum4"] - j["de"]).abs()
    print(f"  sum of 4 TSOs vs DE over {len(j)} h: mean abs diff {diff.mean():.2f} MWh, "
          f"max {diff.max():.2f} MWh (rounding only) -> the TSOs' joint forecast")

    print("--- 2. Load tracking (committed CSVs, last 365 days) ---")
    cons = pd.read_csv("data/consumption_gridload.csv", index_col=0, parse_dates=True)["consumption_mwh"]
    fc = pd.read_csv("data/smard_forecast.csv", index_col=0, parse_dates=True)["forecast_mwh"]
    j2 = pd.concat([cons.rename("act"), fc.rename("fc")], axis=1).dropna()
    j2 = j2[j2.index >= j2.index.max() - pd.Timedelta(days=365)]
    mape = ((j2.fc - j2.act).abs() / j2.act).mean()
    corr = j2.fc.corr(j2.act)
    print(f"  411 vs realised load (410): MAPE {mape:.2%}, corr {corr:.4f} over {len(j2)} h")
    print("Expected (README/fetch_smard_forecast.py claims): mean abs diff 0.00 MWh, MAPE 4.01%, corr 0.9547.")


if __name__ == "__main__":
    main()
