from airflow import DAG
from airflow.operators.bash import BashOperator
from datetime import datetime

default_args = {
    'owner': 'airflow',
    'start_date': datetime(2024, 1, 1),
    'retries': 1,
}

with DAG('german_energy_pipeline',
         default_args=default_args,
         schedule_interval='@daily',
         catchup=False) as dag:

    # Task 1: Check API (Fail Fast)
    t1_check_api = BashOperator(
        task_id='check_api_availability',
        bash_command='curl -fsI https://www.smard.de/app/chart_data/410/DE/index_hour.json'
    )

    # Task 2: Fetch Raw Data (Python -> Postgres)
    t2_fetch_data = BashOperator(
        task_id='fetch_energy_data',
        bash_command='python "$AIRFLOW_HOME/scripts/fetch_energy_data.py"'
    )

    # Task 3: Clean & Test Data (dbt)
    # Runs the SQL model and its tests against the repo's own profile
    # (energy_transform/profiles.yml, mounted into the container).
    # If a test fails, the pipeline stops here.
    t3_dbt_transform = BashOperator(
        task_id='dbt_transform',
        bash_command='cd "$AIRFLOW_HOME/energy_transform" && dbt run --profiles-dir . && dbt test --profiles-dir .'
    )

    # Task 4: Train Model (Python <- Postgres)
    t4_train_model = BashOperator(
        task_id='train_model',
        bash_command='python "$AIRFLOW_HOME/scripts/train_model.py"'
    )

    # Define the Dependency Chain
    t1_check_api >> t2_fetch_data >> t3_dbt_transform >> t4_train_model
