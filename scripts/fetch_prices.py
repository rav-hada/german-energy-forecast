"""Fetch the German day-ahead electricity price from SMARD to a CSV.

Two SMARD series make one history, because the bidding zone changed:
- filter 251: Germany/Austria/Luxembourg, until 30 September 2018
- filter 4169: Germany/Luxembourg, from 1 October 2018

check_day_ahead() rejects any series outside the limits of the auction, so a
wrong filter cannot be saved as a day-ahead price.
"""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

ZONES = [(251, "DE-AT-LU"), (4169, "DE-LU")]
SPLIT = pd.Timestamp("2018-10-01", tz="Europe/Berlin")
OUT_CSV = "data/prices_day_ahead.csv"
FLOOR, CEILING = -500.0, 4000.0  # EUR/MWh, limits of the auction since May 2022 (3,000 before)


def check_day_ahead(prices):
    """Day-ahead prices cannot leave the auction's limits."""
    if prices.empty or not prices.between(FLOOR, CEILING).all():
        raise ValueError(f"Not a day-ahead price: {prices.min()} to {prices.max()} EUR/MWh")


def fetch_zone(filter_id, region):
    base = f"https://www.smard.de/app/chart_data/{filter_id}/{region}/"
    index = requests.get(base + "index_hour.json", timeout=30)
    index.raise_for_status()

    def week(start):
        reply = requests.get(f"{base}{filter_id}_{region}_hour_{start}.json", timeout=30)
        reply.raise_for_status()
        return reply.json()["series"]

    with ThreadPoolExecutor(4) as pool:
        rows = [r for rows in pool.map(week, index.json()["timestamps"]) for r in rows if r[1] is not None]
    df = pd.DataFrame(rows, columns=["ms", "price_eur_mwh"]).drop_duplicates("ms")
    df["timestamp"] = pd.to_datetime(df.pop("ms"), unit="ms", utc=True).dt.tz_convert("Europe/Berlin")
    return df[["timestamp", "price_eur_mwh"]]


def fetch_prices():
    old, new = (fetch_zone(*zone) for zone in ZONES)
    df = pd.concat([old[old.timestamp < SPLIT], new[new.timestamp >= SPLIT]]).sort_values("timestamp")
    check_day_ahead(df.price_eur_mwh)
    df.to_csv(OUT_CSV, index=False)
    print(f"Saved {len(df)} hours to {OUT_CSV}: {df.timestamp.min()} to {df.timestamp.max()}")


if __name__ == "__main__":
    fetch_prices()
