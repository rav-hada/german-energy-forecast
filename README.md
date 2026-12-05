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

All figures are produced by `scripts/decision_analysis.py` from real SMARD
series — national consumption (filter 410) and wholesale day-ahead prices
(filter 413) — on a chronological split with no leakage. Full output, checkable
line by line: [`reports/decision_analysis_2026-12-05.md`](reports/decision_analysis_2026-12-05.md).

Test window: the last full year (8,760 hours).

| Forecaster | Mean absolute error | Error cost at real day-ahead prices | Cost per MWh scheduled |
|---|---:|---:|---:|
| Naive: "same hour last week" | 2,570 MWh/h | EUR 1.95 bn | EUR 4.19 |
| Random Forest (this repo) | 1,554 MWh/h | EUR 1.15 bn | **EUR 2.48** |

The model is ~41% cheaper per MWh scheduled than the baseline a hiring manager
will ask about first. These are national-scale totals; a real supplier's
portfolio is a fraction, so the transferable number is the per-MWh figure.

**Where it bites — the scarcity scenario (worst ISO week of the test year, Jan 2025):**

- A cold snap broke the naive rule: its error that week averaged 7,177 MWh/h
  against a test-year mean of 2,570.
- Settlement cost that single week: **EUR 117.7 m naive vs EUR 32.8 m with the
  model** — the forecast's value concentrates exactly where prices spike.
- One hour tells the story: 8 Jan 2025, 15:00 — €318.74/MWh, actual load 71,169
  MWh vs the naive schedule 53,930 MWh: a €5.5 m hour.

**Cost of being wrong, honestly bounded (labelled assumption, not data):**
this repo holds day-ahead prices only. German schedule errors actually settle
at the imbalance price (reBAP), which is not in this dataset — so the repo
illustrates a 2x-day-ahead imbalance assumption, clearly labelled, and states
that replacing the multiplier with a reBAP feed is what would make it a
measured number.

**Recommendation the analysis supports:**

1. A naive "same-hour-last-week" schedule is hard to beat on smooth national
   load — a model must justify itself in EUR of avoided settlement cost, not
   MAE points. This one does: EUR 2.48 vs EUR 4.19 per MWh scheduled.
2. Forecast work pays in scarce weeks: that is where naive rules break and
   where a hiring manager's money is made or lost.
3. The next real improvement is not a fancier regressor but price-aware
   features (weather, holidays) and an imbalance-price feed.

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
python scripts/fetch_prices.py      # writes data/prices_day_ahead.csv
python scripts/decision_analysis.py # writes reports/decision_analysis_<date>.md
```
Requires: `requests`, `pandas`, `scikit-learn` (`requirements.txt`).

## 📂 Project structure

```text
├── dags/                        # Airflow orchestration
├── scripts/
│   ├── fetch_energy_data.py     # SMARD consumption (filter 410)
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
- Univariate load model: weather and holidays are the obvious next features —
  the cold-snap week in the analysis is exactly where they would pay.
- Error settlement uses day-ahead prices; a reBAP feed would make the imbalance
  cost a measured number instead of a labelled assumption.
- The pipeline forecasts national consumption; a supplier-specific portfolio
  forecast would need meter data, which cannot be public — the repo states this
  rather than pretending otherwise.
