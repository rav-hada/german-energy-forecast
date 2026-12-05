"""Fetch SMARD's own published grid-load forecast (filter 411) to a CSV.

Filter 411 is the Bundesnetzagentur's published day-ahead grid-load
forecast (per the documented SMARD data model; SMARD itself publishes it
alongside the actual grid load, filter 410). This is the company-grade
public reference the decision analysis benchmarks against.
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
