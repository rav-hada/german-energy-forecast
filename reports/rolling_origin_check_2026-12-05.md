# Rolling-origin robustness check — generated 2026-12-05 by scripts/rolling_origin_check.py

Question: does the main analysis's headline — the blend of the repo's
model with the grid operators' published forecast (SMARD 411) beats that
forecast alone — hold across independent years, or is it a one-window
artifact? Same features, same day-ahead cutoff, same seeds, blend weight
fit out of sample on the 90 days before each origin and frozen.

| Origin | Forecaster | MAE (MWh/h) | Cost per MWh scheduled | Improvement vs operators' forecast (+ = better) | Hours |
|---|---|---:|---:|---:|---:|
| 2023 | Naive (floor) | 2,340 | EUR 3.4967 | MAE -20.4% / cost -6.6% | 8760 |
| 2023 | Grid operators' forecast (SMARD 411) | 1,943 | EUR 3.2803 | — | 8760 |
| 2023 | Repo base model (calendar+history) | 1,972 | EUR 2.9246 | MAE -1.5% / cost +10.8% | 8760 |
| 2023 | Blend: base model + operators' forecast | 1,690 | EUR 2.5199 | MAE +13.0% / cost +23.2% | 8760 |
| 2024 | Naive (floor) | 2,656 | EUR 4.1730 | MAE -35.3% / cost -33.5% | 8784 |
| 2024 | Grid operators' forecast (SMARD 411) | 1,963 | EUR 3.1266 | — | 8784 |
| 2024 | Repo base model (calendar+history) | 2,103 | EUR 3.4016 | MAE -7.1% / cost -8.8% | 8784 |
| 2024 | Blend: base model + operators' forecast | 1,772 | EUR 2.7545 | MAE +9.7% / cost +11.9% | 8784 |
| 2024 | Repo weather model | 1,722 | EUR 2.5177 | MAE +12.2% / cost +19.5% | 8339 |
| 2024 | Blend: weather model + operators' forecast | 1,551 | EUR 2.2243 | MAE +21.0% / cost +28.9% | 8339 |
| 2025 | Naive (floor) | 2,616 | EUR 4.2541 | MAE -35.3% / cost -49.8% | 8760 |
| 2025 | Grid operators' forecast (SMARD 411) | 1,933 | EUR 2.8403 | — | 8760 |
| 2025 | Repo base model (calendar+history) | 2,029 | EUR 3.1639 | MAE -5.0% / cost -11.4% | 8760 |
| 2025 | Blend: base model + operators' forecast | 1,743 | EUR 2.5727 | MAE +9.8% / cost +9.4% | 8760 |
| 2025 | Repo weather model | 1,807 | EUR 2.9826 | MAE +6.5% / cost -5.0% | 8760 |
| 2025 | Blend: weather model + operators' forecast | 1,649 | EUR 2.5987 | MAE +14.7% / cost +8.5% | 8760 |
| 2026 | Naive (floor) | 2,815 | EUR 6.4210 | MAE -31.9% / cost -30.4% | 8115 |
| 2026 | Grid operators' forecast (SMARD 411) | 2,135 | EUR 4.9255 | — | 8115 |
| 2026 | Repo base model (calendar+history) | 2,212 | EUR 4.8608 | MAE -3.6% / cost +1.3% | 8115 |
| 2026 | Blend: base model + operators' forecast | 2,000 | EUR 4.5421 | MAE +6.3% / cost +7.8% | 8115 |
| 2026 | Repo weather model | 1,896 | EUR 4.6413 | MAE +11.2% / cost +5.8% | 8113 |
| 2026 | Blend: weather model + operators' forecast | 1,895 | EUR 4.4613 | MAE +11.2% / cost +9.4% | 8113 |

Stated limits: 2023 has no weather variant (the free GFS previous-runs
archive starts 2022-10 — under a year of training); 2026 is the year to
date; per-year denominators differ (each year's base-model scheduled
volume), so compare within a year, not across. The GFS previous-runs
archive has a 445-hour gap at the start of 2024 (Jan 1-19, values absent
for all eight cities): weather-variant rows for that origin cover 8,339
of 8,784 hours against the full-year denominator, so that origin's
weather-variant improvement is somewhat overstated — the base-blend
rows (the 4/4 claim) are like-for-like and unaffected.

Reading (the claim is sized to what this shows):
- Blend: base model + operators' forecast: cheaper per MWh scheduled than the operators' forecast in 4/4 origin years.
- Blend: weather model + operators' forecast: cheaper per MWh scheduled than the operators' forecast in 3/3 origin years.
- The per-year direction, not any single year, is the robustness claim;
  the flagship numbers remain those of the last-365-day window in
  reports/decision_analysis_2026-12-05.md.
