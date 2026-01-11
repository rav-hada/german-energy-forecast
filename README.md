# 🇩🇪 German Energy Consumption Forecaster (End-to-End MLOps)

![Python](https://img.shields.io/badge/Python-3.9-blue)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-2.7-red)
![dbt](https://img.shields.io/badge/dbt-Core-orange)
![Docker](https://img.shields.io/badge/Docker-Compose-blue)
![Postgres](https://img.shields.io/badge/Postgres-13-informational)

## 📌 Project Overview
This project is an **End-to-End MLOps Pipeline** designed to forecast energy consumption in Germany. 

Instead of a static notebook, this is a fully automated **ELT (Extract, Load, Transform)** system that:
1.  **Extracts** real-time power grid data from the **SMARD.de** (Bundesnetzagentur) API.
2.  **Loads** raw data into a local **PostgreSQL** Data Lake.
3.  **Transforms & Tests** data quality using **dbt (Data Build Tool)**.
4.  **Trains** a Random Forest Regressor to predict future consumption.
5.  **Orchestrates** the entire workflow daily using **Apache Airflow**.

The entire infrastructure runs locally in **Docker containers**, costing **€0** to operate while simulating a production-grade Cloud environment.

---

## 🏗️ Architecture

The pipeline follows a modern **ELT** pattern:

```mermaid
graph LR
    A[SMARD API] -->|Extract| B(Python Script)
    B -->|Load Raw| C[(Postgres DB)]
    C -->|dbt Transform| D[Clean Data Table]
    D -->|dbt Test| E{Quality Gate}
    E -->|Pass| F[Train Model]
    E -->|Fail| G[Stop Pipeline]
    F -->|Save Artifact| H[model.pkl]
```

### Tech Stack
- **Orchestration**: Apache Airflow (running in Docker).
- **Data Warehouse**: PostgreSQL (Local).
- **Transformation**: dbt Core (SQL-based transformations & testing).
- **Machine Learning**: Scikit-Learn (Random Forest Regressor).
- **Containerization**: Docker & Docker Compose.

---

## ⚖️ Project Analysis: Pros & Cons
A transparent look at the engineering decisions and current limitations.

### ✅ Strengths (Why this is robust)
- **Idempotency**: The ingestion scripts use `if_exists='replace'`, allowing the pipeline to be re-run multiple times without creating duplicate data or crashing.
- **Data Quality Gate**: Integrated dbt tests (`not_null`, `unique`) serve as a circuit breaker. If the API returns garbage data (e.g., negative energy values), the pipeline stops immediately, preventing the model from training on bad data.
- **Zero-Cost Infrastructure**: Runs entirely on localhost using Docker, proving that complex MLOps skills can be demonstrated without expensive Cloud bills.
- **Leakage Prevention**: The model training strictly uses `shuffle=False` for Time-Series splitting, ensuring we never train on "future" data to predict the past.

### ⚠️ Limitations (Known Shortfalls)
- **Univariate Model**: Currently, the model only uses past consumption to predict future consumption. In reality, energy is heavily driven by Temperature.
  - *Improvement*: Integrate a Weather API (OpenMeteo) to add Temperature as a feature.
- **Holiday Blindness**: The model treats "Easter Monday" like a regular Monday, leading to over-prediction because it doesn't know factories are closed.
  - *Improvement*: Integrate the `holidays` Python library to flag German Public Holidays.
- **Batch Training**: The model is retrained from scratch on the full history daily. While simple, it is less efficient than incremental learning.
  - *Improvement*: Implement "Walk-Forward Validation" to always train on the most recent 24-hour window.
- **Static "Future" Gaps**: We drop the current week's data because the API placeholders are empty.
  - *Improvement*: Implement a "Fill-Forward" imputation strategy to keep the most recent possible data.

---

## 🚀 How to Run Locally
### Prerequisites
- Docker Desktop installed and running.
- VS Code.

### Step 1: Start the Infrastructure
```bash
docker-compose up
```

### Step 2: Access Airflow
1. Go to http://localhost:8080.
2. Login: `admin` / `admin`.
3. Unpause and trigger the `german_energy_pipeline` DAG.

---

## 📂 Project Structure
```bash
├── dags/
│   └── energy_pipeline.py     # Airflow DAG definition
├── scripts/
│   ├── fetch_energy_data.py   # ETL: API -> Postgres
│   ├── train_model.py         # ML: Postgres -> Random Forest
│   └── eda_check.py           # Analysis: Data Quality checks
├── energy_transform/          # dbt Project
│   ├── models/                # SQL transformation logic
│   └── dbt_project.yml        # dbt configuration
├── docker-compose.yaml        # Infrastructure setup
└── README.md                  # Documentation
```
