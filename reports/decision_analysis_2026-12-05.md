# Decision analysis — generated 2026-12-05 by scripts/decision_analysis.py

**Question:** how much electricity should a supplier schedule for tomorrow,
and what does each MWh of forecast error cost when the error settles
against the real day-ahead price?

**Data (real, SMARD.de):** joined hourly rows `104211`
(2015-01-15 .. 2026-12-05),
test window = last 365 days (8761 hours).

## Forecast quality (next-day hourly consumption)

| Forecaster | Mean absolute error (MWh/h) | Error cost at real day-ahead prices | Cost per MWh scheduled |
|---|---:|---:|---:|
| Naive (same hour last week) — the floor, not a company method | 2858 | EUR 2,980,982,414 | EUR 6.3413 |
| SMARD's published grid-load forecast — the company-grade public reference | 2132 | EUR 2,247,279,514 | EUR 4.7805 |
| Random Forest (this repo) | 2258 | EUR 2,248,041,399 | EUR 4.7821 |

**Comparator reading (the claim is sized to what the data shows):**
- The repo's model does NOT beat SMARD's own published forecast on error cost
  per MWh scheduled on this test window (EUR 4.7821
  vs EUR 4.7805). The honest claim is company-grade
  method at zero license cost, fully reproducible, from public sovereign data —
  stated as that, not as an accuracy win.
- Scoring caveat (same one the public reference literature notes): SMARD's forecast
  is scored with the values SMARD publishes now, without its original publication
  time; late corrections to actuals are included. The comparison is therefore an
  estimate, not a measured advantage.
- Versus the naive floor: EUR 732,941,015
  lower settlement cost over the test year for one national-scale schedule (a real
  supplier's portfolio is a fraction — the per-MWh-scheduled figure is the transferable number).

## Scarcity scenario (most expensive ISO week in the test window)

- Week starting 2026-01-05: mean day-ahead price EUR 179.94/MWh.
- Settlement cost that week: naive EUR 317,631,396 vs model EUR 165,727,913.
- SMARD's published forecast that same week: EUR 134,747,868.

## Cost of being wrong — labelled assumption, not data

The repo holds day-ahead prices only. German schedule errors actually settle
at the imbalance price (reBAP), which is not in this dataset. Illustration with a
LABELLED ASSUMPTION of imbalance at 2x the day-ahead price:
the model's test-year error cost would be EUR 4,496,082,798
instead of EUR 2,248,041,399. Replace the multiplier with a
reBAP feed to make it a measured number.

## Recommendation a hiring manager can judge

- A naive 'same-hour-last-week' schedule is hard to beat on a smooth national
  load series; the model must justify itself in EUR of avoided settlement cost,
  not in MAE points.
- Against the company-grade public reference, the repo's model MATCHES SMARD's
  own published forecast on this window; it does not beat it. The claim is
  parity at zero license cost, full reproducibility and public sovereign data —
  never an implied accuracy win.
- The error cost concentrates in scarce, high-price weeks: forecast work pays
  where prices spike, which is also where naive rules break.
- Next real improvement is not a fancier regressor but price-aware features
  (weather, holidays) and an imbalance-price feed to settle errors realistically.
