# Rolling-origin robustness check — generated 2026-12-18 by scripts/rolling_origin_check.py

Question: does the main analysis's headline — the blend of the repo's
model with the grid operators' published forecast (SMARD 411) beats that
forecast alone — hold across independent years, or is it a one-window
artifact? Same features, same day-ahead cutoff, same seeds, blend weight
fit out of sample on the 90 days before each origin and frozen.

Metric: volume at risk = |schedule error| x |day-ahead price| — negative
prices must not reward an error (5.3% of the main window's
8,759 hours are negative, computed on the mirrored eval frame);
signed cash is reported in the main report as context only.

| Origin | Forecaster | MAE (MWh/h) | Volume at risk per MWh scheduled | Improvement vs the operator's forecast on the SAME hours (+ = better) | Hours |
|---|---|---:|---:|---:|---:|
| 2023 | Naive (floor) | 2,340 | EUR 3.9642 | MAE -20.4% / risk -10.4% | 8760 |
| 2023 | Grid operators' forecast (SMARD 411) | 1,943 | EUR 3.5915 | — | 8760 |
| 2023 | Repo base model (calendar+history) | 1,973 | EUR 3.3105 | MAE -1.6% / risk +7.8% | 8760 |
| 2023 | Blend: base model + operators' forecast | 1,682 | EUR 2.8939 | MAE +13.4% / risk +19.4% | 8760 |
| 2024 | Naive (floor) | 2,656 | EUR 3.9583 | MAE -35.3% / risk -32.5% | 8784 |
| 2024 | Grid operators' forecast (SMARD 411) | 1,963 | EUR 2.9881 | — | 8784 |
| 2024 | Repo base model (calendar+history) | 2,097 | EUR 3.1195 | MAE -6.8% / risk -4.4% | 8784 |
| 2024 | Blend: base model + operators' forecast | 1,768 | EUR 2.6519 | MAE +9.9% / risk +11.2% | 8784 |
| 2024 | Repo weather model | 1,722 | EUR 2.6261 | MAE +7.1% / risk +6.3% | 8339 |
| 2024 | Blend: weather model + operators' forecast | 1,551 | EUR 2.3669 | MAE +16.3% / risk +15.5% | 8339 |
| 2025 | Naive (floor) | 2,616 | EUR 4.2313 | MAE -35.3% / risk -41.3% | 8760 |
| 2025 | Grid operators' forecast (SMARD 411) | 1,933 | EUR 2.9939 | — | 8760 |
| 2025 | Repo base model (calendar+history) | 2,027 | EUR 3.2531 | MAE -4.9% / risk -8.7% | 8760 |
| 2025 | Blend: base model + operators' forecast | 1,742 | EUR 2.7255 | MAE +9.9% / risk +9.0% | 8760 |
| 2025 | Repo weather model | 1,807 | EUR 2.9968 | MAE +6.5% / risk -0.1% | 8760 |
| 2025 | Blend: weather model + operators' forecast | 1,649 | EUR 2.6847 | MAE +14.7% / risk +10.3% | 8760 |
| 2026 | Naive (floor) | 2,815 | EUR 6.5158 | MAE -31.9% / risk -32.6% | 8115 |
| 2026 | Grid operators' forecast (SMARD 411) | 2,135 | EUR 4.9133 | — | 8115 |
| 2026 | Repo base model (calendar+history) | 2,212 | EUR 5.1265 | MAE -3.6% / risk -4.3% | 8115 |
| 2026 | Blend: base model + operators' forecast | 2,004 | EUR 4.6230 | MAE +6.1% / risk +5.9% | 8115 |
| 2026 | Repo weather model | 1,896 | EUR 4.5677 | MAE +11.2% / risk +7.0% | 8113 |
| 2026 | Blend: weather model + operators' forecast | 1,895 | EUR 4.4585 | MAE +11.2% / risk +9.2% | 8113 |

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
  (2025: operators EUR 0.16 vs blend EUR 0.59; 2026: operators EUR 1.44 vs blend EUR 1.52 per MWh scheduled); volume at risk stays the ranking metric.
- The per-year direction, not any single year, is the robustness claim;
  the flagship numbers remain those of the last-365-day window in
  reports/decision_analysis_2026-12-18.md.
