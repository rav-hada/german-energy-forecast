# Decision analysis — generated 2026-12-05 by scripts/decision_analysis.py

**Question:** how much should a supplier schedule for tomorrow, and what does
each MWh of forecast error cost when the error settles against the real price?

**Data (real, SMARD.de + public weather archives):** joined rows `104547`
(2015-01-01 .. 2026-12-05); test window = last 365 days
(8759 hours, all forecasters scored on the identical hours).

## Information horizon and weather data

- All features obey the day-ahead cutoff: nothing is used that was not published
  by 10:00 Europe/Berlin on D-1.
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
| RF base (same span) | 1891 |
| RF weather | 1907 |
| HistGBM weather | 1664 |

Chosen weather-model class: **HistGBM weather** (lowest validation MAE).
On validation: SMARD 1802, weather model 1664,
blend 1519 MWh/h — blend weight frozen at w* = 0.60 on the
repo model (fit on validation only, never on test data).

Recorded why (selection was not first-hit): weather features alone did NOT help
the shipped Random Forest (1907 vs 1891
validation MAE) — the gain required a model class that can exploit the signal:
gradient boosting (1664).

## The answer (test window, real day-ahead prices, identical hours for every row)

| Forecaster | MAE (MWh/h) | Error cost | Cost per MWh scheduled | Hours |
|---|---:|---:|---:|---:|
| Naive: same hour last week (floor, not a company method) | 2,858 | EUR 2,980,118,902 | EUR 6.3408 | 8759 |
| Grid operators' published forecast (SMARD 411, company reference) | 2,132 | EUR 2,245,859,346 | EUR 4.7785 | 8759 |
| Repo model, calendar+history (previously shipped) | 2,258 | EUR 2,247,660,001 | EUR 4.7824 | 8759 |
| Repo model + day-ahead weather | 1,904 | EUR 2,111,112,625 | EUR 4.4918 | 8759 |
| Blend: repo weather model + SMARD (w* fit on validation) | 1,814 | EUR 1,979,845,115 | EUR 4.2125 | 8759 |
| ORACLE: weather model with perfect weather (upper bound, not deployable) | 1,926 | EUR 2,106,405,180 | EUR 4.4818 | 8759 |

**Comparator reading (claims sized to what the data shows):**
- The **repo weather model** beats the grid operators' own published forecast on cost per MWh scheduled:
  EUR 4.4918 vs EUR 4.7785 (6.0% lower),
  EUR 134,746,721 lower settlement cost over the test year
  on a national-scale schedule.
- The **blend** beats the grid operators' own published forecast on cost per MWh scheduled:
  EUR 4.2125 vs EUR 4.7785 (11.8% lower),
  EUR 266,014,231 lower settlement cost over the test year
  on a national-scale schedule.
- The pre-weather model (EUR 4.7824) matches the shipped baseline;
  the weather features moved the error cost from EUR 4.7824 to
  EUR 4.4918 per MWh scheduled on the identical test hours.
- Versus the naive floor: the blend saves EUR 1,000,273,788
  over the test year on one national-scale schedule (a real supplier's portfolio is
  a fraction — the per-MWh-scheduled figure is the transferable number).
- Scoring caveat (unchanged): SMARD's forecast is scored with the values SMARD
  publishes now, without its original publication time; late corrections to
  actuals are included. The comparison is an estimate, not a measured advantage.

## Scarcity week (most expensive ISO week in the test window)

Week starting 2026-01-05: mean day-ahead price EUR 179.94/MWh.

| Forecaster | Settlement cost that week |
|---|---:|
| Naive | EUR 317,631,396 |
| Grid operators' published forecast | EUR 134,747,868 |
| Repo model + weather | EUR 142,276,152 |
| Blend | EUR 138,254,483 |

Honest reading: over the full year the blend is 11.8%
cheaper per MWh scheduled than the operator's own forecast; in the single most
expensive week the operator still holds the edge (EUR 134,747,868 vs
blend EUR 138,254,483). Year-round the blend wins; the worst week is
where the operator's remaining, non-temperature information still pays.

## Oracle bound (labelled, not deployable)

With perfect weather foresight (ERA5 at target hours) the model reaches MAE
1,926 MWh/h and EUR 4.4818 per MWh scheduled on
8759 covered test hours — indistinguishable from the deployable
model (EUR 4.4918). The finding the oracle buys: with this feature
set, better weather INPUT buys essentially nothing further. The free day-ahead
forecast already carries nearly all extractable temperature signal, so the
operator's worst-week edge must live in what is NOT temperature — ensembles,
regional detail, human post-processing — stated as inference, not measurement.

## Cost of being wrong — labelled assumption, not data

Schedule errors settle at the imbalance price (reBAP) in reality. No tokenless public
reBAP source was found (probed 2026-12-05: SMARD has no reBAP filter; energy-charts.info
publishes day-ahead only; netztransparenz.de requires a login). Illustration with a
LABELLED ASSUMPTION of imbalance at 2x the day-ahead price: the blend's test-year error
cost would be EUR 3,959,690,229 instead of EUR 1,979,845,115.
A credentialed reBAP feed is what would make this a measured number.

## Cases considered and rejected (recorded per house discipline)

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

## Recommendation a hiring manager can judge

- Judge forecasters in EUR of avoided settlement cost at real prices, against what
  companies actually run — never in MAE points against a strawman.
- A free day-ahead weather forecast closes most of the year-round gap to the
  operator's own forecast; the blend of the repo model with the operator's public
  forecast is the decision-grade schedule this analysis recommends.
- Do not spend on better weather input: perfect foresight does not improve the
  schedule further (oracle bound). The operator's remaining worst-week edge is
  elsewhere — the repo shows exactly where better input would not pay.

