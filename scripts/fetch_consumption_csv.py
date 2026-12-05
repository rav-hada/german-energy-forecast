"""Fetch SMARD actual grid load (filter 410) to a CSV, Berlin-labelled.

The original Docker ingestion converted SMARD's UTC epoch milliseconds
with the container's clock (UTC), silently shifting every timestamp
against the market's Europe/Berlin convention. All three series here
(consumption, day-ahead price, SMARD forecast) are labelled in
Europe/Berlin so the join is on the market's clock.
"""
import requests
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

FILTER_ID = 410
REGION = "DE"
RESOLUTION = "hour"
OUT_CSV = "data/consumption_gridload.csv"


def fetch_consumption():
    print("--- Fetching SMARD actual grid load (filter 410) ---")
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
                "consumption_mwh": value,
            })
    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    print(f"Consumption rows: {len(df)}")
    if not df.empty:
        print(f"Range: {df.timestamp.min()} .. {df.timestamp.max()}")
    df.to_csv(OUT_CSV, index=False)
    print(f"Saved {OUT_CSV}")


if __name__ == "__main__":
    fetch_consumption()
