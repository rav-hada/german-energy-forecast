import requests
import pandas as pd
from datetime import datetime, timezone
from sqlalchemy import create_engine
import os

# Configuration
FILTER_ID = 410  
REGION = "DE"
RESOLUTION = "hour" 
DB_CONNECTION = 'postgresql+psycopg2://airflow:airflow@postgres/airflow'

def fetch_data():
    print("--- Starting Data Extraction ---")
    
    # 1. Get Timestamps (Weekly buckets)
    timestamp_url = f"https://www.smard.de/app/chart_data/{FILTER_ID}/{REGION}/index_{RESOLUTION}.json"
    response = requests.get(timestamp_url)
    timestamps = response.json().get('timestamps', [])
    
    # Get last 400 weeks (~7.5 years)
    recent_timestamps = timestamps[-400:] 
    print(f"Fetching data for {len(recent_timestamps)} weeks...")

    all_data = []
    
    # 2. Loop through weeks and download
    for ts in recent_timestamps:
        data_url = f"https://www.smard.de/app/chart_data/{FILTER_ID}/{REGION}/{FILTER_ID}_{REGION}_{RESOLUTION}_{ts}.json"
        resp = requests.get(data_url)
        if resp.status_code == 200:
            data = resp.json()['series']
            for entry in data:
                # entry is [timestamp_in_milliseconds, value]
                all_data.append({
                    'timestamp': datetime.fromtimestamp(entry[0]/1000, tz=timezone.utc).replace(tzinfo=None),
                    'consumption_mwh': entry[1]
                })

    # 3. Create DataFrame
    df = pd.DataFrame(all_data)
    print(f"Downloaded {len(df)} rows.")

    # 4. Load into Postgres
    print("Loading data into Postgres...")
    engine = create_engine(DB_CONNECTION)
    
    # 'if_exists="replace"' means: "Delete the old table and write a fresh one"
    # This is perfect for a portfolio project to avoid duplicates easily.
    df.to_sql('energy_raw', con=engine, if_exists='replace', index=False)
    
    print("--- Success! Data loaded to table 'energy_raw' ---")

if __name__ == "__main__":
    fetch_data()