import pandas as pd
from sqlalchemy import create_engine

# Database Connection
DB_CONNECTION = 'postgresql+psycopg2://airflow:airflow@postgres/airflow'

def run_eda():
    print("--- Starting Exploratory Data Analysis (EDA) ---")
    
    # 1. Load Raw Data
    engine = create_engine(DB_CONNECTION)
    print("Reading data from 'energy_raw' table...")
    df = pd.read_sql("SELECT * FROM energy_raw ORDER BY timestamp ASC", engine)
    
    # 2. Check for Missing Values (Nulls)
    # Filter the dataframe to show ONLY rows where consumption is missing
    missing_data = df[df['consumption_mwh'].isnull()]
    
    num_missing = len(missing_data)
    print(f"\nFound {num_missing} rows with missing 'consumption_mwh'.")
    
    if num_missing > 0:
        print("\n--- INVESTIGATION: WHEN ARE THESE MISSING VALUES? ---")
        
        # Show the first few missing dates
        print("First 5 missing timestamps:")
        print(missing_data['timestamp'].head(5).to_string(index=False))
        
        # Show the last few missing dates
        print("\nLast 5 missing timestamps:")
        print(missing_data['timestamp'].tail(5).to_string(index=False))
        
        # Check if they are contiguous (all in a row) or scattered
        # We check the min and max date of the missing block
        min_missing = missing_data['timestamp'].min()
        max_missing = missing_data['timestamp'].max()
        print(f"\nRange of missing data: {min_missing} to {max_missing}")
        
        # Logic check: Is this the 'Future Tail'?
        # We compare the start of missing data to the end of the whole dataset
        dataset_end = df['timestamp'].max()
        if max_missing == dataset_end:
            print(">> DIAGNOSIS: The missing values are at the VERY END of the dataset.")
            print(">> LIKELY CAUSE: Future dates provided by API that haven't happened yet.")
        else:
            print(">> DIAGNOSIS: Missing values are SCATTERED or in the PAST.")
            print(">> WARNING: This requires deeper investigation.")

    else:
        print("No missing values found.")

    print("\n--- EDA Complete ---")

if __name__ == "__main__":
    run_eda()