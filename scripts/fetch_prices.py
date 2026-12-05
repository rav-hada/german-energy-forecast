"""Fetch SMARD wholesale day-ahead prices (filter 413) to a CSV.

Same pattern as fetch_energy_data.py: weekly buckets from the public
chart_data endpoints. Standalone-runnable so the decision analysis
does not need Docker/Postgres; the DAG keeps its own copy in Postgres.
"""
import requests
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

FILTER_ID = 413  # SMARD wholesale day-ahead price, EUR/MWh
REGION = "DE"
RESOLUTION = "hour"
OUT_CSV = "data/prices_day_ahead.csv"


def fetch_prices():
    print("--- Fetching SMARD day-ahead prices (filter 413) ---")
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
                "price_eur_mwh": value,
            })

    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    print(f"Price rows: {len(df)}")
    if not df.empty:
        print(f"Range: {df.timestamp.min()} .. {df.timestamp.max()}")
    df.to_csv(OUT_CSV, index=False)
    print(f"Saved {OUT_CSV}")


if __name__ == "__main__":
    fetch_prices()
