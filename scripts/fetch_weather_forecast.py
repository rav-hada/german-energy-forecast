"""Fetch the day-ahead weather forecast a German supplier actually has in hand.

Source: Open-Meteo "Previous Runs" archive (previous-runs-api.open-meteo.com),
hourly `temperature_2m_previous_day1` = the weather forecast AS ISSUED on the
UTC day before each target hour (00 UTC initialisation, 24-47h lead) -- the
information class a day-ahead load schedule is genuinely issued with.
Tokenless, no API key, free for non-commercial use.

Model choice (candidates probed 2026-12-05, non-null archive depth measured):
- gfs_seamless (NOAA GFS): day-ahead values back to 2022-10. PICKED --
  deepest archive (~2 extra winters of training), free global model, exactly
  what a supplier without a weather-vendor contract can pull at zero cost.
  (Verified: the API's default "best match" returns values identical to
  gfs_seamless for the same window.)
- icon_seamless (DWD ICON) / ecmwf_ifs025: day-ahead values only from
  2024-01-19 (~1.5 fewer years). REJECTED (archive depth).
- DWD opendata GRIB2 model runs: primary source but GB-scale bulk downloads;
  not reproducible on a laptop. REJECTED (cost).
- ERA5 reanalysis: observations, not a forecast. Used only as the labelled
  "recent observed weather" proxy and oracle upper bound (see
  fetch_weather_actuals.py), never as a forecast feature.

Output: data/weather_forecast.csv -- one row per hour on the Europe/Berlin
clock (matching the SMARD CSVs): per-city forecast temperature plus
`temp_fc_c`, the population-weighted national forecast temperature.
City weights = city-proper population (millions, 2022, Destatis) -- public
figures, recorded here for checkability.
"""
import time
import requests
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
OUT_CSV = "data/weather_forecast.csv"
ARCHIVE_START = "2022-10-01"  # the previous-runs archive begins Oct 2022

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
    """One year-chunked call per city; returns UTC-indexed forecast temps."""
    this_year = datetime.now(BERLIN).year
    end_latest = (datetime.now(BERLIN).date() - pd.Timedelta(days=1)).isoformat()
    frames = []
    for year in range(2022, this_year + 1):
        start = f"{year}-01-01" if year > 2022 else ARCHIVE_START
        end = f"{year}-12-31" if year < this_year else end_latest
        url = (
            "https://previous-runs-api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}&models=gfs_seamless"
            f"&hourly=temperature_2m_previous_day1&timezone=UTC"
            f"&start_date={start}&end_date={end}"
        )
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        js = resp.json()
        if js.get("error"):
            raise RuntimeError(f"{name} {year}: {js.get('reason')}")
        frames.append(
            pd.DataFrame(
                {
                    "time_utc": pd.to_datetime(js["hourly"]["time"], utc=True),
                    name: js["hourly"]["temperature_2m_previous_day1"],
                }
            )
        )
        print(f"  {name} {year}: {len(frames[-1])} hours")
        time.sleep(0.3)  # be polite to a free API
    return pd.concat(frames).set_index("time_utc").dropna()


def fetch_weather_forecast():
    print("--- Fetching day-ahead weather forecasts (DWD ICON via Open-Meteo previous runs) ---")
    merged = None
    for name, lat, lon, _pop in CITIES:
        city = fetch_city(name, lat, lon)
        merged = city if merged is None else merged.join(city, how="outer")
    merged = merged.sort_index()

    weights = {name: pop for name, _lat, _lon, pop in CITIES}
    total_pop = sum(weights.values())
    merged["temp_fc_c"] = sum(
        (merged[name] * pop / total_pop) for name, pop in weights.items()
    )

    out = merged.reset_index()
    out["timestamp"] = out["time_utc"].dt.tz_convert(BERLIN)
    out = out.drop(columns="time_utc").set_index("timestamp").sort_index()

    # Berlin clock sanity: DST-transition hours must not duplicate
    out = out[~out.index.duplicated(keep="first")]
    out.reset_index().to_csv(OUT_CSV, index=False)

    print(f"Rows: {len(out)} ({out.index.min()} .. {out.index.max()})")
    print(f"National weighted forecast temp: mean {out.temp_fc_c.mean():.2f} C")
    print(f"Saved {OUT_CSV}")


if __name__ == "__main__":
    fetch_weather_forecast()
