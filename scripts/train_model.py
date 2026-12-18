import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error
from sqlalchemy import create_engine
import pickle
import os
from pathlib import Path

# Database Connection
DB_CONNECTION = f"postgresql+psycopg2://airflow:airflow@{os.getenv('POSTGRES_HOST', 'postgres')}/airflow"
MODEL_DIR = Path(__file__).resolve().parents[1] / 'data' / 'models'

def train():
    print("--- Starting Model Training ---")
    
    # 1. Load Data from Postgres
    engine = create_engine(DB_CONNECTION)
    print("Reading data from 'clean_energy_data' table...")
    
    # We strictly order by timestamp to ensure the 'shift' logic works correctly
    df = pd.read_sql("SELECT * FROM clean_energy_data ORDER BY timestamp ASC", engine)
    
    print(f"Loaded {len(df)} rows of clean data.")
    
    # 2. Feature Engineering
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # Same hour one week earlier: always published when the forecast is issued at noon
    # the day before. Yesterday's afternoon hours would not be.
    df['consumption_lag_7d'] = df['consumption_mwh'].shift(168)
    
    # Time Features
    df['hour'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.dayofweek
    
    # Drop the first week, which has no earlier value
    df = df.dropna()
    
    # 3. Split Data
    features = ['consumption_lag_7d', 'hour', 'day_of_week']
    target = 'consumption_mwh'
    
    X = df[features]
    y = df[target]
    
    # shuffle=False keeps the split chronological: train on the past, test on the future
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)
    
    # 4. Train Model
    print(f"Training on {len(X_train)} rows. Testing on {len(X_test)} rows.")
    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    
    # 5. Evaluate
    predictions = model.predict(X_test)
    mae = mean_absolute_error(y_test, predictions)
    print(f"Model Performance - MAE: {mae:.2f} MWh")
    
    # 6. Save Model
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with open(MODEL_DIR / 'energy_model.pkl', 'wb') as f:
        pickle.dump(model, f)
    
    print("Model saved successfully.")

if __name__ == "__main__":
    train()
