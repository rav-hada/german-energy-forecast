# Decision analysis — generated 2026-12-18 by scripts/decision_analysis.py

**Question:** how much should a supplier schedule for tomorrow, and what does
each MWh of forecast error cost when the error settles against the real price?

**Data (real, SMARD.de + public weather archives):** joined rows `104451`
(2015-01-05 .. 2026-12-05); test window = last 365 days
(8759 hours, all forecasters scored on the identical hours).

**Metric — volume at risk:** errors settle as exposure,
|schedule error| x |day-ahead price| — the desk pays the spread whether long
or short. 5.3% of test hours carry negative prices, so a raw |error| x
price metric would silently REWARD errors in those hours and understate
the cost of being wrong by 4% on this window (absolute
prices avoid this).
Signed cash (error x price) is context only: with day-ahead prices as the
settlement proxy it flatters systematically over-forecasting models,
which real imbalance settlement does not pay.

## Information horizon and weather data

- All features obey the measured-safe day-ahead cutoff: nothing is used that
  was not public before the ~12:00 D-1 issuance (the 24h known window ends at
  the D-1 07:00 row, public ~09:10 at SMARD's measured <=1.1h delay).
- Day-ahead forecast temperature: NOAA GFS, **as issued** on the UTC day before
  each target hour (Open-Meteo previous-runs archive; tokenless). Proof it is a
  real forecast, not re-labelled actuals: MAE vs observed 0.90 C, corr 0.9908
  over 36132 overlapping hours.
- Observed temperature: ERA5 reanalysis (proxy for weather known at issuance;
  0 recent hours backfilled with the forecast where ERA5 lags).
- National temperature = population-weighted mean of 8 German cities (city-proper
  populations, 2022, Destatis — recorded in scripts/fetch_weather_forecast.py).
- Holidays: federal public holidays only (bundesweite gesetzliche Feiertage),
  computed by computus; regional holidays are a stated limit.

## Model selection (validation window 2025-09-06 .. 2025-12-05, test window untouched)

| Candidate (same training span, Oct 2022 → validation start) | Validation MAE (MWh/h) |
|---|---:|
| RF base (same span) | 1920 |
| RF weather | 1922 |
| HistGBM weather | 1755 |

Chosen weather-model class: **HistGBM weather** (lowest validation MAE).
On validation: SMARD 1802, weather model 1755,
blend 1594 MWh/h — blend weight frozen at w* = 0.55 on the
repo model (fit on validation only, never on test data).

Recorded why (selection was not first-hit): weather features alone did NOT help
the baseline Random Forest (1922 vs 1920
validation MAE) — the gain required a model class that can exploit the signal:
gradient boosting (1755).

## The answer (test window, real day-ahead prices, identical hours for every row)

| Forecaster | MAE (MWh/h) | Volume at risk | Per MWh scheduled | Signed cash (context) | Hours |
|---|---:|---:|---:|---:|---:|
| Naive: same hour last week (floor, not a company method) | 2,858 | EUR 3,010,445,972 | EUR 6.4010 | EUR 594,094,264 | 8759 |
| Grid operators' published forecast (SMARD 411, company reference) | 2,132 | EUR 2,247,427,529 | EUR 4.7786 | EUR 605,371,765 | 8759 |
| Repo model, calendar+history (baseline) | 2,279 | EUR 2,391,010,173 | EUR 5.0839 | EUR 587,117,975 | 8759 |
| Repo model + day-ahead weather | 1,956 | EUR 2,136,274,307 | EUR 4.5423 | EUR 647,125,238 | 8759 |
| Blend: repo weather model + SMARD (w* fit on validation) | 1,844 | EUR 2,006,248,919 | EUR 4.2658 | EUR 628,336,175 | 8759 |
| ORACLE: weather model with perfect weather (upper bound, not deployable) | 1,961 | EUR 2,132,902,803 | EUR 4.5351 | EUR 630,550,091 | 8759 |

**Comparator reading (claims sized to what the data shows):**
- The **repo weather model** beats the grid operators' own published forecast on volume at risk per MWh scheduled:
  EUR 4.5423 vs EUR 4.7786 (4.9% lower),
  EUR 111,153,222 lower volume at risk over the test year
  on a national-scale schedule.
- The **blend** beats the grid operators' own published forecast on volume at risk per MWh scheduled:
  EUR 4.2658 vs EUR 4.7786 (10.7% lower),
  EUR 241,178,610 lower volume at risk over the test year
  on a national-scale schedule.
- The calendar+history model alone (EUR 5.0839) does NOT beat the
  grid operators' forecast (EUR 4.7786) on this window: the free
  weather forecast (EUR 4.5423) and above all the blend
  (EUR 4.2658) are what turn the repo from parity-or-worse into a win.
- Versus the naive floor: the blend saves EUR 1,004,197,053
  over the test year on one national-scale schedule (a real supplier's portfolio is
  a fraction — the per-MWh-scheduled figure is the transferable number).
- On signed cash (context only) the ranking REVERSES: the grid operators' forecast
  ranks ahead of every row including the blend (EUR 1.29
  vs EUR 1.34/MWh scheduled) — it over-forecasts on
  average, which that measure favours; a balancing group pays the spread either way,
  which is exactly why volume at risk, not signed cash, is the ranking metric.
- Scoring caveat (unchanged): SMARD's forecast is scored with the values SMARD
  publishes now, without its original publication time; late corrections to
  actuals are included. The comparison is an estimate, not a measured advantage.

## Scarcity week (most expensive ISO week in the test window)

Week starting 2026-11-23: mean day-ahead price EUR 245.18/MWh.

| Forecaster | Volume at risk that week |
|---|---:|
| Naive | EUR 206,255,695 |
| Grid operators' published forecast | EUR 145,443,510 |
| Repo model + weather | EUR 168,653,791 |
| Blend | EUR 157,733,379 |
| Oracle: perfect weather foresight (not deployable) | EUR 167,429,100 |

Reading: over the full year the blend is 10.7%
cheaper per MWh scheduled than the operator's own forecast; in the single most
expensive week the operator still holds the edge (EUR 145,443,510 vs
blend EUR 157,733,379). Even the oracle with perfect weather loses this
week (EUR 167,429,100) — so better temperature input alone does not
close the worst-week gap; we infer the operator's other information does.

## Oracle bound (labelled, not deployable)

With perfect weather foresight (ERA5 at target hours) the model reaches MAE
1,961 MWh/h and EUR 4.5351 per MWh scheduled on
8759 covered test hours — indistinguishable from the deployable
model (EUR 4.5423). The finding the oracle buys: with this feature
set, better weather INPUT buys essentially nothing further. The free day-ahead
forecast already carries nearly all extractable temperature signal; better
temperature input alone does not close the operator's worst-week edge — we
infer the gap lives in ensembles, regional detail, or human post-processing.

## Cost of being wrong — labelled assumption, not data

Schedule errors settle at the imbalance price (reBAP) in reality. No tokenless public
reBAP source was found (probed 2026-12-05: no documented SMARD filter; energy-charts.info
publishes day-ahead only; netztransparenz.de requires a login). Illustration with a
LABELLED ASSUMPTION of imbalance at 2x the day-ahead price: the blend's test-year
volume at risk would be EUR 4,012,497,838 instead of EUR 2,006,248,919.
A credentialed reBAP feed is what would make this a measured number.

## Cases considered and rejected

- Weather source: GFS previous-runs picked (deepest tokenless archive, back to 2022-10;
  DWD ICON / ECMWF previous-runs only reach 2024-01; DWD GRIB bulk rejected as GB-scale;
  ERA5 rejected as a forecast feature — observations, would leak.
- Model class: RF vs HistGradientBoosting — decided on validation, not test.
- Blend design: weight fit on out-of-sample validation days and frozen (rolling daily
  refits rejected: in-sample forecast bias; 365 refits rejected: cost without gain).
- Settlement: reBAP unobtainable tokenless; intraday prices also absent from the free
  sources — day-ahead benchmark kept, assumption labelled, sources probed and named.
- Rejected project pivots: day-ahead PRICE forecasting (no public reference to beat),
  battery arbitrage (needs an asset model the data cannot support), EEX hedging (no
  free forward data). The scheduling question keeps the repo checkable end to end.

## Recommendation

- Judge forecasters in EUR of avoided settlement cost at real prices, against what
  companies actually run — never in MAE points against a strawman.
- A free day-ahead weather forecast closes most of the year-round gap to the
  operator's own forecast; the blend of the repo model with the operator's public
  forecast is the decision-grade schedule this analysis recommends.
- Do not spend on better weather input: perfect foresight does not improve the
  schedule further (oracle bound). The operator's remaining worst-week edge is
  elsewhere — the repo shows exactly where better input would not pay.

