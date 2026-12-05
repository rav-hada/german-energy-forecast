"""Fetch observed (reanalysis) temperatures -- NOT a forecast.

Source: Open-Meteo ERA5 archive (archive-api.open-meteo.com), hourly
`temperature_2m`. ERA5 is a reanalysis: it represents the weather that was
actually observed, which is why it is used in this repo ONLY as:

  1. the "recent observed weather" feature at issuance time (yesterday's
     weather was known when the day-ahead schedule was issued), with the
     caveat that ERA5 publishes with a few days' delay, so the most recent
     hours are backfilled with the previous-day FORECAST (counted and
     reported by the analysis);
  2. the ORACLE upper bound -- what the weather model would score with
     perfect weather foresight (labelled oracle, never a deployable number).

It is never used as a forecast feature. That would leak and inflate results.

Output: data/weather_actuals.csv -- per-city observed temperature plus
`temp_act_c`, the population-weighted national observed temperature, on the
Europe/Berlin clock (matching the SMARD CSVs).
"""
import time
import requests
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
OUT_CSV = "data/weather_actuals.csv"

# (name, lat, lon, population in millions, city proper, 2022 -- Destatis)
CITIES = [
    ("berlin", 52.52, 13.41, 3.66),
    ("hamburg", 53.55, 9.99, 1.85),
    ("munich", 48.14, 11.58, 1.49),
    ("cologne", 50.94, 6.96, 1.08),
    ("frankfurt", 50.11, 8.68, 0.76),
    ("stuttgart", 48.78, 9.18, 0.63),
    ("duesseldorf", 51.23, 6.77, 0.62),
    ("leipzig", 51.34, 12.37, 0.60),
]


def fetch_city(name, lat, lon):
    this_year = datetime.now(BERLIN).year
    end_latest = (datetime.now(BERLIN).date() - pd.Timedelta(days=1)).isoformat()
    frames = []
    for year in range(2022, this_year + 1):
        start = f"{year}-01-01"
        end = f"{year}-12-31" if year < this_year else end_latest
        url = (
            "https://archive-api.open-meteo.com/v1/archive"
            f"?latitude={lat}&longitude={lon}&hourly=temperature_2m"
            f"&timezone=UTC&start_date={start}&end_date={end}"
        )
        resp = requests.get(url, timeout=90)
        resp.raise_for_status()
        js = resp.json()
        if js.get("error"):
            raise RuntimeError(f"{name} {year}: {js.get('reason')}")
        frames.append(
            pd.DataFrame(
                {
                    "time_utc": pd.to_datetime(js["hourly"]["time"], utc=True),
                    name: js["hourly"]["temperature_2m"],
                }
            )
        )
        print(f"  {name} {year}: {len(frames[-1])} hours")
        time.sleep(0.3)
    return pd.concat(frames).set_index("time_utc").dropna()


def fetch_weather_actuals():
    print("--- Fetching observed temperatures (ERA5 via Open-Meteo archive) ---")
    merged = None
    for name, lat, lon, _pop in CITIES:
        city = fetch_city(name, lat, lon)
        merged = city if merged is None else merged.join(city, how="outer")
    merged = merged.sort_index()

    weights = {name: pop for name, _lat, _lon, pop in CITIES}
    total_pop = sum(weights.values())
    merged["temp_act_c"] = sum(
        (merged[name] * pop / total_pop) for name, pop in weights.items()
    )

    out = merged.reset_index()
    out["timestamp"] = out["time_utc"].dt.tz_convert(BERLIN)
    out = out.drop(columns="time_utc").set_index("timestamp").sort_index()
    out = out[~out.index.duplicated(keep="first")]
    out.reset_index().to_csv(OUT_CSV, index=False)

    print(f"Rows: {len(out)} ({out.index.min()} .. {out.index.max()})")
    print("NOTE: ERA5 publishes with a few days' delay; a missing recent tail")
    print("is expected and is handled (and counted) in the analysis.")
    print(f"Saved {OUT_CSV}")


if __name__ == "__main__":
    fetch_weather_actuals()
