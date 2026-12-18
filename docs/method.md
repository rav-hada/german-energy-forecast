# Method

How the numbers in the README are produced. Every figure comes from `scripts/decision_analysis.py` or `scripts/rolling_origin_check.py`.

## What the model may know

A day-ahead schedule goes out around 12:00 the day before delivery. The model only uses data that was public by then:

- **Load history** stops at 07:00 the day before. SMARD publishes that hour by about 09:10.
- **Weather** is the NOAA GFS forecast as issued the day before, from Open-Meteo's archive of past runs. It differs from observed temperature by 0.90 C on average (correlation 0.9908), as a real forecast should.
- **Observed temperature** (ERA5) appears only for hours already past, and in the oracle row, which shows the best any temperature feed could do.

`tests/test_decision_analysis.py` fails if a feature reads past the cutoff.

## How a miss is priced

`volume at risk = |actual demand - forecast| x |day-ahead price|`

Both sides are absolute because 7.8% of test hours had negative prices. A plain `error x price` would reward mistakes in those hours and understate the cost by about 11%. Signed cash is shown in the report for context.

German schedule errors are finally settled at the imbalance price (reBAP), whose feed needs a login. Day-ahead prices are the public benchmark used here.

## Choosing the model and the blend

The model type and the blend weight were both chosen on a 90-day validation window (6 September to 5 December 2025), then frozen before scoring the test year. Gradient boosting won over a random forest because it made use of the weather signal. The weight came out at 0.55 weather model, 0.45 operators' forecast.

## The benchmark

SMARD series 411 is the German grid operators' joint day-ahead load forecast. Its four control areas (50Hertz, Amprion, TenneT, TransnetBW) add up to the national series exactly, and it tracks actual load at 4.01% average error. `scripts/verify_smard_411_provenance.py` repeats both checks against the live API. SMARD shows current values without their original publication time, so the comparison uses the forecast as published today.

## Four-year check

The blend weight is refitted before each calendar year and tested on that year. The blend beats the operators' forecast in all four: 2023 by 15.9% (load history only, since the weather archive starts in October 2022), 2024 by 15.7%, 2025 by 10.5% and 2026 to date by 9.0%. The weather archive has a 445-hour gap in January 2024; that year is compared on the 8,339 hours both forecasts cover.

## The winter spike week

In the most expensive week of the test year (5 to 11 January 2026, mean day-ahead price EUR 179.94/MWh) the operators' forecast did better: EUR 138.4 m at risk against EUR 150.9 m for the blend and EUR 326.8 m for the naive forecast. Perfect temperature data would not have closed that gap, so the next improvement lies in other inputs, such as regional detail.

## Scope

- An offline backtest of national grid load. A single supplier would train on its own meter data; the EUR-per-MWh figure is the one that carries over.
- Federal public holidays are modelled, regional ones are not.
- Timestamps keep their UTC offset, so the 25-hour day in October has 25 rows. The pipeline table stores UTC for the same reason.
