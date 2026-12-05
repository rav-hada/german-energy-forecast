"""Fetch the day-ahead grid-load forecast published on SMARD (filter 411).

Filter 411 is the German grid operators' day-ahead grid-load prognosis
(SMARD's "Prognostizierter Stromverbrauch - Gesamt" series). PROVENANCE,
stated as measured (2026-12-05), not as a documentation claim:
- The per-control-area 411 series (50Hertz, Amprion, TenneT, TransnetBW)
  sum to the DE value with 0.00 MWh mean absolute difference over the
  overlapping control-area window (max 0.01 MWh, rounding only) -- the four
  TSOs' joint forecast, not a platform-internal product.
- DE 411 tracks realised grid load (filter 410) at 4.01% MAPE and 0.9547
  correlation over the last 365 days on this repo's committed data.
The filter was identified empirically and is pinned by the measurements
above, which are reproduced from scratch by
scripts/verify_smard_411_provenance.py (tokenless); this is the
company-grade public reference the decision analysis benchmarks against.
"""
import requests
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

FILTER_ID = 411
REGION = "DE"
RESOLUTION = "hour"
OUT_CSV = "data/smard_forecast.csv"


def fetch_forecast():
    print("--- Fetching SMARD grid-load forecast (filter 411) ---")
    index_url = f"https://www.smard.de/app/chart_data/{FILTER_ID}/{REGION}/index_{RESOLUTION}.json"
    timestamps = requests.get(index_url, timeout=30).json().get("timestamps", [])
    print(f"Week buckets available: {len(timestamps)}")
    rows = []
    for ts in timestamps:
        data_url = (
            f"https://www.smard.de/app/chart_data/{FILTER_ID}/{REGION}/"
            f"{FILTER_ID}_{REGION}_{RESOLUTION}_{ts}.json"
        )
        resp = requests.get(data_url, timeout=30)
        if resp.status_code != 200:
            continue
        for ts_ms, value in resp.json()["series"]:
            if value is None:
                continue
            rows.append({
                "timestamp": datetime.fromtimestamp(ts_ms / 1000, tz=ZoneInfo("Europe/Berlin")),
                "forecast_mwh": value,
            })
    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    print(f"Forecast rows: {len(df)}")
    if not df.empty:
        print(f"Range: {df.timestamp.min()} .. {df.timestamp.max()}")
    df.to_csv(OUT_CSV, index=False)
    print(f"Saved {OUT_CSV}")


if __name__ == "__main__":
    fetch_forecast()
