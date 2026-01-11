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
        bash_command='curl -I https://www.smard.de/app/chart_data/410/DE/index_hour.json'
    )

    # Task 2: Fetch Raw Data (Python -> Postgres)
    t2_fetch_data = BashOperator(
        task_id='fetch_energy_data',
        bash_command='python /opt/airflow/scripts/fetch_energy_data.py'
    )

    # Task 3: Clean & Test Data (dbt)
    # This runs the SQL model we built AND the tests.
    # If the "not_null" test fails, the pipeline stops here.
    t3_dbt_transform = BashOperator(
        task_id='dbt_transform',
        bash_command='cd /opt/airflow/energy_transform && dbt run && dbt test'
    )

    # Task 4: Train Model (Python <- Postgres)
    t4_train_model = BashOperator(
        task_id='train_model',
        bash_command='python /opt/airflow/scripts/train_model.py'
    )

    # Define the Dependency Chain
    t1_check_api >> t2_fetch_data >> t3_dbt_transform >> t4_train_model