# 🇩🇪 German Energy: What Does a Forecast Error Cost — and Can You Beat the Grid Operator's Own Forecast?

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

> **How much should we schedule for tomorrow — and can a free, fully
> reproducible model beat the grid operator's own published forecast on the
> cost of being wrong?**

This is the decision a short-term trading desk at a supplier (Stadtwerke,
renewable marketers, industrial BUs) pays an analyst to answer. A model that
says "consumption fluctuates" answers nothing; a model that says "your
schedule error will cost X EUR less than the operator's own forecast, and here
is exactly where it still loses" answers the decision.

## 📊 The answer, from real data (no synthetic numbers in this section)

All figures are produced by `scripts/decision_analysis.py` from five real
public series, labelled on the market's Europe/Berlin clock, chronological
split, no leakage (every feature obeys the measured-safe information horizon:
nothing is used that was not already public when the ~12:00 D-1 day-ahead
schedule is issued — the known-load window ends at the D-1 07:00 row, public
by ~09:10 at SMARD's measured <=1.1 h publication delay, and the weather
enters as the forecast **as issued the day before**, never as observations).
Full checkable output:
[`reports/decision_analysis_2026-12-05.md`](reports/decision_analysis_2026-12-05.md).

| Forecaster | MAE (MWh/h) | Volume at risk | Volume at risk per MWh scheduled |
|---|---:|---:|---:|
| Naive: "same hour last week" (the floor, not a company method) | 2,858 | EUR 3.519 bn | EUR 7.48 |
| **Grid operators' published day-ahead forecast** (SMARD 411, the company-grade public reference) | 2,132 | EUR 2.511 bn | EUR 5.34 |
| Repo model, calendar + history (previous release) | 2,274 | EUR 2.767 bn | EUR 5.88 |
| **Repo model + free day-ahead weather forecast** | 1,956 | EUR 2.385 bn | **EUR 5.07** |
| **Blend: repo weather model + the grid operators' forecast** | **1,844** | **EUR 2.239 bn** | **EUR 4.76** |
| Oracle: perfect weather foresight (upper bound, not deployable) | 1,961 | EUR 2.365 bn | EUR 5.03 |

Test window: the last full year (8,759 hours, every forecaster scored on the
identical hours).

The comparator itself is identified by measurement, not by a documentation
claim: SMARD filter 411 is the German grid operators' joint day-ahead
grid-load prognosis — its four control-area series (50Hertz, Amprion,
TenneT, TransnetBW) sum to the DE value exactly (0.00 MWh mean difference
over the overlapping control-area window), and it tracks realised load at
4.01% MAPE / 0.955 correlation. The measurements are stated in `scripts/fetch_smard_forecast.py`
and reproduced from scratch by `scripts/verify_smard_411_provenance.py`.

**The metric — volume at risk:** errors settle as exposure,
`|schedule error| x |day-ahead price|` — the desk pays the spread whether
long or short. 7.8% of test hours carry negative prices, so a raw
`|error| x price` metric silently REWARDS errors in those hours and
understates the cost of being wrong by ~11% on this window; the earlier
version of this README used it (found by an independent cross-check,
verified on the repo's own data, fixed — every number below is post-fix).
Signed cash (`error x price`) is context only and lives in the report — on it
the ranking would REVERSE: the operators' forecast (EUR 1.65/MWh) ranks ahead
of the blend (EUR 1.75) because it over-forecasts on average, which that
measure favours; a balancing group pays the spread either way, which is
exactly why volume at risk is the ranking metric.

**Not a one-year artifact:** the blend's win holds across rolling
calendar-year origins — in 2023, 2024, 2025 and 2026-to-date it carries
less volume at risk per MWh scheduled than the grid operators' own
forecast in every year, including the base-model blend that uses no
weather at all. Full table:
[`reports/rolling_origin_check_2026-12-05.md`](reports/rolling_origin_check_2026-12-05.md).

**The claim, sized to what the data shows:**
- The **blend** — this repo's weather model combined with the operators' own
  public forecast (weight 0.55/0.45, fit out-of-sample on a validation window,
  then frozen) — **beats the grid operators' own published forecast by 10.8%**
  on volume at risk per MWh scheduled (EUR 4.76 vs EUR 5.34): EUR 272 m lower
  volume at risk over the test year on a national-scale schedule. The repo's
  weather model alone beats it by 5.0%. The challenge the company cannot wave
  away: their own forecast plus one free, independent model beats their
  forecast alone.
- **Independently audited, then tightened twice:** the division's verifier
  found the known-load window leaked 1-2 h past the cutoff (fixed: window
  ends at the strictly-safe D-1 07:00 row), and an independent builder
  cross-check found the raw |error| x price metric rewarded errors in
  negative-price hours (fixed: volume at risk, above). Every number on this
  page is post-fix.
- The calendar+history model alone LOSES to the operators' forecast on both
  accuracy (2,274 vs 2,132 MAE) and risk (EUR 5.88 vs EUR 5.34) — the free
  weather forecast and the combination are what win.
- The weather input is **free**: NOAA GFS day-ahead forecasts as issued
  (Open-Meteo previous-runs archive, tokenless, no API key), proven to be real
  forecasts (MAE 0.90 C vs observed, corr 0.9908) — never re-labelled actuals.
- **The spending answer (oracle bound):** perfect weather foresight reaches
  EUR 5.03/MWh — within 0.8% of the free forecast (EUR 5.07). Better
  weather *input* buys almost nothing further here; the free forecast already
  carries nearly all extractable temperature signal. Do not buy vendor weather
  for this decision.
- **The honest residual:** in the single most expensive ISO week of the test
  window (Jan 2026, mean day-ahead price EUR 179.94/MWh) the operator still
  wins — EUR 138.4 m vs the blend's EUR 150.9 m (naive: EUR 326.8 m). Year-round
  the blend wins; better temperature input alone does not close that worst-week
  gap (even the oracle with perfect weather loses it), and the residual is
  attributed, as labelled inference, to the operator's ensembles, regional
  detail and human post-processing.
- Scoring caveat: SMARD's forecast is scored with the values SMARD publishes
  now, without its original publication time; the comparison is an estimate,
  not a measured advantage.

**Cost of being wrong, honestly bounded (labelled assumption, not data):**
German schedule errors actually settle at the imbalance price (reBAP), for
which no tokenless public source exists (probed and named in the report:
SMARD has no reBAP filter; energy-charts.info publishes day-ahead only;
netztransparenz.de requires a login). The report illustrates a 2x-day-ahead
imbalance assumption, clearly labelled, and states that a credentialed reBAP
feed is what would make it a measured number.

**Recommendation the analysis supports:**
1. Judge a forecaster in EUR of avoided volume at risk at real prices —
   against what companies actually run, not a strawman.
2. Run the blend: the operator's public forecast plus one free independent
   model is the decision-grade day-ahead schedule on this data.
3. Do not spend on better weather input; the oracle bound shows where better
   input would not pay, and the worst-week residual shows where the real
   frontier is.

## 🏗️ The system behind the answer (End-to-End MLOps)

The numbers are not from a notebook; they come from a fully automated **ELT**
pipeline plus a standalone, checkable decision layer:

1. **Extract** real-time grid data from the **SMARD.de** (Bundesnetzagentur) API
   — actual grid load (filter 410), the operator's own published day-ahead
   forecast (filter 411), wholesale day-ahead prices (filter 413) — and the
   day-ahead weather forecast as issued (NOAA GFS via the Open-Meteo
   previous-runs archive) plus observed temperature (ERA5).
2. **Load** raw data into a local **PostgreSQL** data lake.
3. **Transform & test** with **dbt** (`not_null` / `unique` / quality gates).
4. **Train** with model-class selection on a validation window the test data
   never touches (Random Forest vs gradient boosting; boosting wins because
   it can exploit the weather signal — recorded in the report).
5. **Blend** the model with the operator's public forecast (weight fit on
   validation only, then frozen).
6. **Settle** every schedule error at real prices in the decision analysis,
   with a labelled oracle bound and a labelled imbalance assumption.
7. **Orchestrate** the pipeline daily with **Apache Airflow**, all in
   **Docker**, at EUR 0 infrastructure cost.

```mermaid
graph LR
    A[SMARD: load + prices + operator forecast] -->|Extract| B(Python)
    W[Weather: GFS day-ahead forecast + ERA5] -->|As-issued, no leakage| B
    B -->|Load Raw| C[(Postgres)]
    C -->|dbt Transform + Test| D{Quality Gate}
    D -->|Fail| F[Stop Pipeline]
    D -->|Pass| E[Model selection on validation]
    E --> G[Weather model + blend]
    G --> H[Settle error at real prices]
    H --> I[EUR cost + recommendation]
```

### Tech stack
- **Orchestration**: Apache Airflow (in Docker)
- **Warehouse**: PostgreSQL (local)
- **Transformation & tests**: dbt Core
- **ML**: scikit-learn (Random Forest baseline; HistGradientBoosting chosen on
  validation; chronological splits, day-ahead cutoff, no leakage)
- **Data**: SMARD.de public API + Open-Meteo public archives (GFS
  previous-runs, ERA5) — all tokenless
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
python scripts/fetch_consumption_csv.py    # data/consumption_gridload.csv (410)
python scripts/fetch_prices.py            # data/prices_day_ahead.csv (413)
python scripts/fetch_smard_forecast.py    # data/smard_forecast.csv (411)
python scripts/fetch_weather_forecast.py  # data/weather_forecast.csv (GFS as issued)
python scripts/fetch_weather_actuals.py   # data/weather_actuals.csv (ERA5)
python scripts/decision_analysis.py       # -> reports/decision_analysis_<date>.md
python scripts/rolling_origin_check.py   # -> reports/rolling_origin_check_<date>.md
pytest                                    # settlement, cutoff-leakage, DST & README-pin tests
```
Requires: `requests`, `pandas`, `scikit-learn`, `pytest` (`requirements.txt`). The
analysis is deterministic (fixed seeds) — reruns reproduce the report
byte-identically.

## 📂 Project structure

```text
├── dags/                        # Airflow orchestration
├── scripts/
│   ├── fetch_consumption_csv.py # SMARD actual grid load (filter 410)
│   ├── fetch_smard_forecast.py  # grid operators' day-ahead forecast (411; provenance measured in-file)
│   ├── verify_smard_411_provenance.py # reproduces the 411 measurements from scratch
│   ├── fetch_prices.py          # SMARD day-ahead prices (filter 413)
│   ├── fetch_weather_forecast.py# GFS day-ahead forecast, as issued (previous runs)
│   ├── fetch_weather_actuals.py # ERA5 observed temperature (proxy + oracle bound)
│   ├── train_model.py           # pipeline model training (Airflow)
│   ├── decision_analysis.py     # EUR cost, blend, oracle bound, model selection
│   └── rolling_origin_check.py  # does the blend's win hold across years?
├── energy_transform/            # dbt project (models + tests)
├── data/                        # fetched series (committed for reproducibility)
├── reports/                     # generated decision analyses
└── docker-compose.yaml
```

## ⚖️ Engineering decisions and limits

**Strengths**
- **Data-quality gate**: dbt tests stop the pipeline before the model trains on
  bad data.
- **Leakage prevention**: chronological splits only; every feature — including
  the weather — obeys the measured-safe day-ahead cutoff (the known-load
  window ends at the D-1 07:00 row, public ~09:10 at SMARD's measured
  <=1.1 h delay, strictly before the ~12:00 issuance; the forecast enters as
  issued the day before, never as same-day observations; observed temperature
  appears only as what that same window knew, or as the labelled oracle).
  Independently audited by the division's verifier; a cutoff defect it found
  was fixed and every reported number regenerated post-fix.
- **Model discipline**: the model class and the blend weight are chosen on a
  validation window that the reported test window never touches; nothing is
  selected on the numbers it is judged on.
- **Truth discipline**: every EUR figure is computed by a committed script from
  real API data; the two non-data elements (imbalance multiplier, oracle) are
  labelled as assumption/bound in code, README and report; the weather source
  candidates and their measured archive depths are recorded in the fetcher.
- **Zero-cost infrastructure**: production-grade stack, localhost Docker, and
  every data source is free and tokenless.

**Known limits (the honest list)**
- The blend beats the operator's published forecast year-round, but NOT in the
  single most expensive week of the test window (EUR 150.9 m vs EUR 138.4 m);
  the oracle bound shows that better temperature input alone does not close
  that residual — the remaining edge is attributed to the operator's ensembles /
  regional detail / human post-processing, as inference, not measurement.
- The GFS previous-runs archive starts Oct 2022 (measured; DWD ICON and ECMWF
  previous-runs reach only Jan 2024 — candidates probed and recorded). The
  weather model therefore trains on ~3.2 years (Oct 2022 to the test-window
  start) while the baseline trains on 10:
  a stated handicap that makes any win conservative. The archive also has a
  445-hour gap at the start of 2024 (Jan 1-19, values absent for all eight
  cities); weather-variant rows for that origin cover 8,339 of 8,784 hours —
  stated in the rolling check, base-model rows are unaffected.
- Holidays: federal public holidays only (computed by computus); regional
  holidays are not modelled.
- Error settlement is scored at day-ahead prices; reBAP needs a credentialed
  feed (no tokenless public source exists — probed and named in the report).
- The pipeline forecasts national grid load; a supplier-specific portfolio
  forecast would need meter data, which cannot be public — the repo states
  this rather than pretending otherwise.
- A real 2-hour timestamp shift (UTC container clock vs the market's
  Europe/Berlin labels) was found in the original Docker ingestion and is
  fixed in the CSV fetchers; all series share one clock.
- **DST edge in the dbt staging model:** `scripts/fetch_energy_data.py` writes
  naive UTC timestamps into `energy_raw`, so `clean_energy_data.sql`
  (`timestamp::timestamp`) preserves every hour cleanly. Feeding local times
  without a zone, or text with offsets, into that naive cast would collapse the
  repeated 02:00 autumn fall-back hour into a duplicate timestamp and fail the
  dbt `unique` test loudly. The standalone analysis CSVs store explicit offsets
  and preserve all 25 hours on DST fall-back days (verified in
  `tests/test_decision_analysis.py`).
