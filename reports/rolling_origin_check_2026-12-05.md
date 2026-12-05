# Rolling-origin robustness check — generated 2026-12-05 by scripts/rolling_origin_check.py

Question: does the main analysis's headline — the blend of the repo's
model with the grid operators' published forecast (SMARD 411) beats that
forecast alone — hold across independent years, or is it a one-window
artifact? Same features, same day-ahead cutoff, same seeds, blend weight
fit out of sample on the 90 days before each origin and frozen.

Metric: volume at risk = |schedule error| x |day-ahead price| — negative
prices must not reward an error (7.8% of the main window's
8,759 hours are negative, computed on the mirrored eval frame);
signed cash is reported in the main report as context only.

| Origin | Forecaster | MAE (MWh/h) | Volume at risk per MWh scheduled | Improvement vs the operator's forecast on the SAME hours (+ = better) | Hours |
|---|---|---:|---:|---:|---:|
| 2023 | Naive (floor) | 2,340 | EUR 5.2968 | MAE -20.4% / risk -16.5% | 8760 |
| 2023 | Grid operators' forecast (SMARD 411) | 1,943 | EUR 4.5465 | — | 8760 |
| 2023 | Repo base model (calendar+history) | 1,972 | EUR 4.4161 | MAE -1.5% / risk +2.9% | 8760 |
| 2023 | Blend: base model + operators' forecast | 1,690 | EUR 3.8252 | MAE +13.0% / risk +15.9% | 8760 |
| 2024 | Naive (floor) | 2,656 | EUR 5.3757 | MAE -35.3% / risk -35.4% | 8784 |
| 2024 | Grid operators' forecast (SMARD 411) | 1,963 | EUR 3.9702 | — | 8784 |
| 2024 | Repo base model (calendar+history) | 2,103 | EUR 4.3940 | MAE -7.1% / risk -10.7% | 8784 |
| 2024 | Blend: base model + operators' forecast | 1,772 | EUR 3.5939 | MAE +9.7% / risk +9.5% | 8784 |
| 2024 | Repo weather model | 1,722 | EUR 3.4500 | MAE +7.1% / risk +6.8% | 8339 |
| 2024 | Blend: weather model + operators' forecast | 1,551 | EUR 3.1180 | MAE +16.3% / risk +15.7% | 8339 |
| 2025 | Naive (floor) | 2,616 | EUR 4.7810 | MAE -35.3% / risk -44.2% | 8760 |
| 2025 | Grid operators' forecast (SMARD 411) | 1,933 | EUR 3.3162 | — | 8760 |
| 2025 | Repo base model (calendar+history) | 2,029 | EUR 3.6405 | MAE -5.0% / risk -9.8% | 8760 |
| 2025 | Blend: base model + operators' forecast | 1,743 | EUR 3.0114 | MAE +9.8% / risk +9.2% | 8760 |
| 2025 | Repo weather model | 1,807 | EUR 3.3534 | MAE +6.5% / risk -1.1% | 8760 |
| 2025 | Blend: weather model + operators' forecast | 1,649 | EUR 2.9687 | MAE +14.7% / risk +10.5% | 8760 |
| 2026 | Naive (floor) | 2,815 | EUR 7.6588 | MAE -31.9% / risk -38.4% | 8115 |
| 2026 | Grid operators' forecast (SMARD 411) | 2,135 | EUR 5.5341 | — | 8115 |
| 2026 | Repo base model (calendar+history) | 2,212 | EUR 5.9848 | MAE -3.6% / risk -8.1% | 8115 |
| 2026 | Blend: base model + operators' forecast | 2,000 | EUR 5.2586 | MAE +6.3% / risk +5.0% | 8115 |
| 2026 | Repo weather model | 1,896 | EUR 5.1702 | MAE +11.2% / risk +6.5% | 8113 |
| 2026 | Blend: weather model + operators' forecast | 1,895 | EUR 5.0337 | MAE +11.2% / risk +9.0% | 8113 |

Stated limits: 2023 has no weather variant (the free GFS previous-runs
archive starts 2022-10 — under a year of training); 2026 is the year to
date; per-year denominators differ (each year's base-model scheduled
volume), so compare within a year, not across. Weather-variant rows are
scored like-for-like: against the operator's forecast on the SAME covered
hours with the matched denominator. The GFS archive gap (Jan 1-19 2024,
445 h, all eight cities) leaves that origin's weather rows 8,339 of
8,784 hours — the comparison is exact on those hours.

Reading (the claim is sized to what this shows):
- Blend: base model + operators' forecast: less volume at risk per MWh scheduled than the operators' forecast (on the same hours) in 4/4 origin years.
- Blend: weather model + operators' forecast: less volume at risk per MWh scheduled than the operators' forecast (on the same hours) in 3/3 origin years.
- On signed cash (context only, never the ranking metric) the operators'
  forecast also ranks ahead of the weather blend in 2025, 2026
  (2025: operators EUR 0.46 vs blend EUR 0.93; 2026: operators EUR 1.83 vs blend EUR 1.94 per MWh scheduled); volume at risk stays the ranking metric.
- The per-year direction, not any single year, is the robustness claim;
  the flagship numbers remain those of the last-365-day window in
  reports/decision_analysis_2026-12-05.md.
