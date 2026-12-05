# Rolling-origin robustness check — generated 2026-12-05 by scripts/rolling_origin_check.py

Question: does the main analysis's headline — the blend of the repo's
model with the grid operators' published forecast (SMARD 411) beats that
forecast alone — hold across independent years, or is it a one-window
artifact? Same features, same day-ahead cutoff, same seeds, blend weight
fit out of sample on the 90 days before each origin and frozen.

| Origin | Forecaster | MAE (MWh/h) | Cost per MWh scheduled | Improvement vs operators' forecast (+ = better) | Hours |
|---|---|---:|---:|---:|---:|
| 2023 | Naive (floor) | 2,340 | EUR 3.4973 | MAE -20.4% / cost -6.6% | 8760 |
| 2023 | Grid operators' forecast (SMARD 411) | 1,943 | EUR 3.2809 | — | 8760 |
| 2023 | Repo base model (calendar+history) | 1,948 | EUR 2.8761 | MAE -0.2% / cost +12.3% | 8760 |
| 2023 | Blend: base model + operators' forecast | 1,675 | EUR 2.4985 | MAE +13.8% / cost +23.8% | 8760 |
| 2024 | Naive (floor) | 2,656 | EUR 4.1789 | MAE -35.3% / cost -33.5% | 8784 |
| 2024 | Grid operators' forecast (SMARD 411) | 1,963 | EUR 3.1311 | — | 8784 |
| 2024 | Repo base model (calendar+history) | 2,096 | EUR 3.7325 | MAE -6.8% / cost -19.2% | 8784 |
| 2024 | Blend: base model + operators' forecast | 1,764 | EUR 2.9334 | MAE +10.1% / cost +6.3% | 8784 |
| 2024 | Repo weather model | 1,751 | EUR 2.5821 | MAE +10.8% / cost +17.5% | 8339 |
| 2024 | Blend: weather model + operators' forecast | 1,564 | EUR 2.2795 | MAE +20.3% / cost +27.2% | 8339 |
| 2025 | Naive (floor) | 2,616 | EUR 4.2565 | MAE -35.3% / cost -49.8% | 8760 |
| 2025 | Grid operators' forecast (SMARD 411) | 1,933 | EUR 2.8419 | — | 8760 |
| 2025 | Repo base model (calendar+history) | 2,030 | EUR 3.1534 | MAE -5.0% / cost -11.0% | 8760 |
| 2025 | Blend: base model + operators' forecast | 1,731 | EUR 2.5625 | MAE +10.4% / cost +9.8% | 8760 |
| 2025 | Repo weather model | 1,767 | EUR 2.9408 | MAE +8.6% / cost -3.5% | 8760 |
| 2025 | Blend: weather model + operators' forecast | 1,622 | EUR 2.5544 | MAE +16.1% / cost +10.1% | 8760 |
| 2026 | Naive (floor) | 2,815 | EUR 6.4255 | MAE -31.9% / cost -30.4% | 8115 |
| 2026 | Grid operators' forecast (SMARD 411) | 2,135 | EUR 4.9290 | — | 8115 |
| 2026 | Repo base model (calendar+history) | 2,190 | EUR 4.7890 | MAE -2.6% / cost +2.8% | 8115 |
| 2026 | Blend: base model + operators' forecast | 1,998 | EUR 4.5427 | MAE +6.4% / cost +7.8% | 8115 |
| 2026 | Repo weather model | 1,889 | EUR 4.6453 | MAE +11.5% / cost +5.8% | 8113 |
| 2026 | Blend: weather model + operators' forecast | 1,886 | EUR 4.4498 | MAE +11.7% / cost +9.7% | 8113 |

Stated limits: 2023 has no weather variant (the free GFS previous-runs
archive starts 2022-10 — under a year of training); 2026 is the year to
date; per-year denominators differ (each year's base-model scheduled
volume), so compare within a year, not across.

Reading (the claim is sized to what this shows):
- Blend: base model + operators' forecast: cheaper per MWh scheduled than the operators' forecast in 4/4 origin years.
- Blend: weather model + operators' forecast: cheaper per MWh scheduled than the operators' forecast in 3/3 origin years.
- The per-year direction, not any single year, is the robustness claim;
  the flagship numbers remain those of the last-365-day window in
  reports/decision_analysis_2026-12-05.md.
