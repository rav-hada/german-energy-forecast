# Weather meets the grid: a day-ahead power demand forecast for Germany

**The problem.** German power suppliers buy tomorrow's electricity before noon. Every wrong demand forecast is paid for in euros, most of all in peak hours.

**The result.** A forecast that blends free public weather data with the grid operators' own published forecast puts **10.8% less money at risk** than the operators' forecast alone: EUR 4.76 instead of EUR 5.34 per MWh scheduled, about **EUR 272M** over a test year for the whole German grid.

**How it was tested.** A full-year backtest on 8,759 hours the model had never seen, priced at real German day-ahead prices. The blend also beat the operators in 4 of 4 years, 2023 to 2026 (2023 without weather data, as that archive starts in late 2022).

![Cost of forecast errors by forecaster, in EUR per MWh scheduled](reports/figures/cost_per_mwh.svg)

## Results

| Forecaster | MAE (MWh/h) | Volume at risk | Per MWh scheduled |
|---|---:|---:|---:|
| Naive: same hour last week | 2,858 | EUR 3.519 bn | EUR 7.48 |
| Calendar + history only | 2,274 | EUR 2.767 bn | EUR 5.88 |
| Grid operators' published day-ahead forecast | 2,132 | EUR 2.511 bn | EUR 5.34 |
| Free public weather model | 1,956 | EUR 2.385 bn | EUR 5.07 |
| Oracle: perfect temperature hindsight | 1,961 | EUR 2.365 bn | EUR 5.03 |
| **Blend: weather model + operators' forecast** | **1,844** | **EUR 2.239 bn** | **EUR 4.76** |

*MAE is the average miss. Volume at risk is the size of each miss times that hour's power price.*

What a trading desk can take from this:

- **Run the blend.** The operators' forecast carries industrial schedules that weather data misses; the weather model adds what the operators miss.
- **Skip the paid weather feed.** Free NOAA forecasts land within 0.8% of perfect temperature hindsight (EUR 5.07 vs EUR 5.03).
- **Watch winter price spikes.** In the most expensive week of the test year, 5 to 11 January 2026, the operators' forecast was still the better one. [Details](docs/method.md#the-winter-spike-week).

## How far can it be trusted?

| Question | Answer |
|---|---|
| Is the saving more than luck? | Yes: cheaper on 66% of 366 days, p = 0.00002 (Diebold-Mariano test) |
| 80% range | holds 78.6% of hours, ± 2,938 MWh on average |
| 95% range | holds 94.3% of hours, ± 4,744 MWh on average |
| Does it help every month? | No: it cost 0.6% more in January 2026 and 3.9% more in the last weeks of December 2025 |

Each range comes from the blend's own misses over the previous 90 days, using only hours published before the forecast is issued. The ranges run too narrow when demand shifts quickly: in the first days of December 2026 the 80% range held only 51.5% of hours. A monthly check marks any month where the blend costs more than the operators' forecast. [All months](reports/reliability.md).

## How it works

```mermaid
graph LR
    A["Public data<br/>grid load, prices, weather"] --> B["Forecast demand<br/>known by 07:00 the day before"]
    B --> C["Blend with the operators<br/>55% weather model, 45% operators"]
    C --> D["Price every miss<br/>at real day-ahead prices"]
```

1. **Collect public data.** Grid load, the operators' forecast and power prices from SMARD.de; weather forecasts exactly as NOAA issued them the day before.
2. **Forecast demand.** A gradient-boosting model uses only what was known by 07:00 the day before.
3. **Blend.** The 55/45 weights were fixed on a separate 90-day window before the test year.
4. **Price every miss.** Every forecaster is scored on the same hours.

The reasoning behind each choice is in [docs/method.md](docs/method.md), and the full output is in [the decision report](reports/decision_analysis_2026-12-05.md) and [the four-year check](reports/rolling_origin_check_2026-12-05.md).

## Run it

**Reproduce the results** (Python 3.11 or newer, no Docker, no API key; the data is in the repo, so this takes about a minute):

```bash
git clone https://github.com/rav-hada/german-energy-forecast.git
cd german-energy-forecast
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python scripts/decision_analysis.py      # the results table above
python scripts/reliability_check.py      # ranges, significance, month by month
python scripts/rolling_origin_check.py   # the four-year check
pytest                                   # 17 tests
```

Each script writes a dated report to `reports/`. To use newer data, run the `scripts/fetch_*.py` scripts first.

**Run the daily pipeline** (Docker):

```bash
docker compose up -d
```

Open `http://localhost:8080` (local login `admin` / `admin`), then switch on and trigger `german_energy_pipeline`. It fetches grid load into PostgreSQL, cleans and tests it with dbt, and trains a baseline model. A failed data test stops the run before training.

## Stack

Python, pandas, scikit-learn · PostgreSQL · dbt Core · Apache Airflow · Docker Compose · pytest

## Project map

```text
scripts/            data fetchers, the decision analysis, the four-year check
dags/               Airflow pipeline: fetch, dbt, train
energy_transform/   dbt model and data tests
data/               public input series, committed so results reproduce
reports/            generated results
docs/method.md      data timing, scoring, the winter spike, scope
tests/              pricing, data timing, clock changes, README figures
```

## Data and licence

Grid load, forecasts and prices: Bundesnetzagentur | SMARD.de (CC BY 4.0). Weather: NOAA GFS and ERA5 via Open-Meteo (CC BY 4.0). Code: [MIT](LICENSE).

Built by [Gaurav Hada](https://github.com/rav-hada).
