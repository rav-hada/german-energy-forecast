# 🇩🇪 German Energy: What Does a Forecast Error Cost?

![Python](https://img.shields.io/badge/Python-3.9-blue)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-2.7-red)
![dbt](https://img.shields.io/badge/dbt-Core-orange)
![Docker](https://img.shields.io/badge/Docker-Compose-blue)
![Postgres](https://img.shields.io/badge/Postgres-13-informational)

## ❓ The question this repo answers

A German power supplier must tell the day-ahead auction, one day in advance, how
much energy it will need each hour tomorrow. Whatever that schedule gets wrong
has to be settled on the short-term market — at the day-ahead price as the
tradeable benchmark, and in reality at the German imbalance price, which during
scarcity deviates sharply from it.

> **How much should we schedule for tomorrow — and what does each MWh of
> forecast error cost us when the error settles against the real price?**

This is the decision a short-term trading desk at a supplier (Stadtwerke,
renewable marketers, industrial BUs) pays an analyst to answer. A model that
says "consumption fluctuates" answers nothing; a model that says "your schedule
error will cost you X EUR this week, concentrated in these hours, against the
naive baseline" answers the decision.

## 📊 The answer, from real data (no synthetic numbers in this section)

All figures are produced by `scripts/decision_analysis.py` from three real SMARD
series — actual grid load (filter 410), the Bundesnetzagentur's own published
day-ahead grid-load forecast (filter 411), and wholesale day-ahead prices
(filter 413) — labelled on the market's Europe/Berlin clock, chronological split,
no leakage (the model sees only hours published by 10:00 the day before, the
real information horizon of a day-ahead schedule). Full checkable output:
[`reports/decision_analysis_2026-12-05.md`](reports/decision_analysis_2026-12-05.md).

Test window: the last full year (8,761 hours, Dec 2025 – Dec 2026).

| Forecaster | Mean absolute error | Error cost at real day-ahead prices | Cost per MWh scheduled |
|---|---:|---:|---:|
| Naive: "same hour last week" (the floor, not a company method) | 2,858 MWh/h | EUR 2.98 bn | EUR 6.34 |
| **SMARD's published grid-load forecast** (the company-grade public reference) | **2,132 MWh/h** | **EUR 2.247 bn** | **EUR 4.78** |
| Random Forest (this repo) | 2,258 MWh/h | EUR 2.248 bn | EUR 4.78 |

**The claim, sized to what the data shows:** the repo's model MATCHES the grid
operator's own published forecast on error cost (EUR 4.78 per MWh scheduled,
within 0.1% of SMARD's) — it does not beat it. What the repo offers is that
parity at zero license cost, from public sovereign data, fully reproducible
from three scripts — not an accuracy win. Beating the naive floor is the floor
itself, not a result: EUR 733 m lower settlement cost over the test year on a
national-scale schedule; the per-MWh-scheduled figure is the transferable number.

**Scarcity scenario (most expensive ISO week of the test window, Jan 2026,
mean day-ahead price EUR 179.94/MWh):** naive EUR 317.6 m, this repo's model
EUR 165.7 m, SMARD's own forecast EUR 134.7 m. In the worst week the grid
operator's forecast is still better — the honest gap a weather-aware model
would have to close.

**Cost of being wrong, honestly bounded (labelled assumption, not data):**
this repo holds day-ahead prices only; German schedule errors actually settle
at the imbalance price (reBAP), which is not in this dataset. The report
illustrates a 2x-day-ahead imbalance assumption, clearly labelled, and states
that a reBAP feed is what would make it a measured number.

**Recommendation the analysis supports:**

1. Judge a forecaster in EUR of avoided settlement cost at real prices, not in
   MAE points — and against what companies actually run, not a strawman.
2. Parity with the grid operator's published forecast is achievable with
   calendar + load history alone, at zero cost — which makes it a credible
   internal baseline for any supplier.
3. The path to actually beating the reference is known and named: weather
   features (the operator's forecasters have them; this model does not) and an
   imbalance-price feed to settle errors realistically.

## 🏗️ The system behind the answer (End-to-End MLOps)

The numbers above are not from a notebook; they come from a fully automated
**ELT** pipeline that a supplier would actually run:

1. **Extract** real-time grid data from the **SMARD.de** (Bundesnetzagentur) API
   — consumption (filter 410) and wholesale day-ahead prices (filter 413).
2. **Load** raw data into a local **PostgreSQL** data lake.
3. **Transform & test** with **dbt** (`not_null` / `unique` / quality gates).
4. **Train** a Random Forest regressor on lag and calendar features to predict
   next-day hourly consumption.
5. **Settle** the schedule against real prices in the decision analysis.
6. **Orchestrate** everything daily with **Apache Airflow**, all in **Docker**,
   at EUR 0 infrastructure cost.

```mermaid
graph LR
    A[SMARD API: load + prices] -->|Extract| B(Python)
    B -->|Load Raw| C[(Postgres)]
    C -->|dbt Transform + Test| D{Quality Gate}
    D -->|Pass| E[Train RF Model]
    D -->|Fail| F[Stop Pipeline]
    E --> G[Schedule Forecast]
    G --> H[Settle error at real prices]
    H --> I[EUR cost + recommendation]
```

### Tech stack
- **Orchestration**: Apache Airflow (in Docker)
- **Warehouse**: PostgreSQL (local)
- **Transformation & tests**: dbt Core
- **ML**: scikit-learn (Random Forest regressor, chronological split, no leakage)
- **Data**: SMARD.de public API (consumption + day-ahead prices)
- **Containerization**: Docker & Docker Compose

## 🚀 How to run

### Pipeline (Docker)
```bash
git clone https://github.com/rav-hada/german-energy-forecast.git
cd german-energy-forecast
docker-compose up -d --build
```
1. Fetch data: `docker exec -it <airflow_container> python scripts/fetch_energy_data.py`
   (and `python scripts/fetch_prices.py` for the price series).
2. Trigger the Airflow DAG for transform + train.

### Decision analysis (standalone, no Docker needed)
```bash
python scripts/fetch_consumption_csv.py  # data/consumption_gridload.csv (410)
python scripts/fetch_prices.py          # data/prices_day_ahead.csv (413)
python scripts/fetch_smard_forecast.py  # data/smard_forecast.csv (411)
python scripts/decision_analysis.py     # -> reports/decision_analysis_<date>.md
```
Requires: `requests`, `pandas`, `scikit-learn` (`requirements.txt`).

## 📂 Project structure

```text
├── dags/                        # Airflow orchestration
├── scripts/
│   ├── fetch_consumption_csv.py # SMARD actual grid load (filter 410)
│   ├── fetch_smard_forecast.py   # SMARD's own day-ahead forecast (filter 411)
│   ├── fetch_prices.py          # SMARD day-ahead prices (filter 413)
│   ├── train_model.py           # Random Forest training
│   └── decision_analysis.py     # the EUR cost of forecast error
├── energy_transform/            # dbt project (models + tests)
├── data/                        # fetched series (gitignored artifacts)
├── reports/                     # generated decision analyses
└── docker-compose.yaml
```

## ⚖️ Engineering decisions and limits

**Strengths**
- **Data-quality gate**: dbt tests stop the pipeline before the model trains on
  bad data.
- **Leakage prevention**: chronological splits only (`shuffle=False`), features
  built from past hours only.
- **Truth discipline**: every EUR figure is computed by a committed script from
  real API data; the one assumption (imbalance multiplier) is labelled in code,
  README and report.
- **Zero-cost infrastructure**: production-grade stack, localhost Docker.

**Known limits (the honest list)**
- The model does NOT beat the grid operator's published forecast (filter 411);
  it matches it. The named path to beating it: weather features, which the
  operator's forecasters have and this model deliberately lacks.
- A real 2-hour timestamp shift was found in the original Docker ingestion
  (UTC container clock vs the market's Europe/Berlin labels) and is fixed in
  the CSV fetchers; all three series now share one clock.
- Error settlement uses day-ahead prices; a reBAP feed would make the imbalance
  cost a measured number instead of a labelled assumption.
- The pipeline forecasts national consumption; a supplier-specific portfolio
  forecast would need meter data, which cannot be public — the repo states this
  rather than pretending otherwise.
