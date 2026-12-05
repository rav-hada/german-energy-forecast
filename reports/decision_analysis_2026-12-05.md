# Decision analysis — generated 2026-12-05 by scripts/decision_analysis.py

**Question:** how much electricity should a supplier schedule for tomorrow,
and what does each MWh of forecast error cost when the error settles
against the real day-ahead price?

**Data (real, SMARD.de):** joined hourly rows `66702`
(2018-05-27 .. 2026-01-05),
test window = last 365 days (8760 hours).

## Forecast quality (next-day hourly consumption)

| Forecaster | Mean absolute error (MWh/h) | Error cost at real day-ahead prices | Cost per MWh scheduled |
|---|---:|---:|---:|
| Naive (same hour last week) | 2570 | EUR 1,949,543,072 | EUR 4.1857 |
| Random Forest (this repo) | 1554 | EUR 1,153,254,559 | EUR 2.4761 |

**Value of the better forecast over the test year:**
EUR 796,288,513
lower settlement cost for one national-scale schedule (the repo forecasts
national consumption; a real supplier's portfolio is a fraction of this —
the per-MWh-scheduled figure is the transferable number).

## Scarcity scenario (most expensive ISO week in the test window)

- Week starting 2025-01-06: mean day-ahead price EUR 86.69/MWh.
- Settlement cost that week: naive EUR 117,661,838 vs model EUR 32,848,069.

## Cost of being wrong — labelled assumption, not data

The repo holds day-ahead prices only. German schedule errors actually settle
at the imbalance price (reBAP), which is not in this dataset. Illustration with a
LABELLED ASSUMPTION of imbalance at 2x the day-ahead price:
the model's test-year error cost would be EUR 2,306,509,117
instead of EUR 1,153,254,559. Replace the multiplier with a
reBAP feed to make it a measured number.

## Recommendation a hiring manager can judge

- A naive 'same-hour-last-week' schedule is hard to beat on a smooth national
  load series; the model must justify itself in EUR of avoided settlement cost,
  not in MAE points.
- The error cost concentrates in scarce, high-price weeks: forecast work pays
  where prices spike, which is also where naive rules break.
- Next real improvement is not a fancier regressor but price-aware features
  (weather, holidays) and an imbalance-price feed to settle errors realistically.
