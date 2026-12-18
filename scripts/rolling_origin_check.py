"""Rolling-origin robustness check: is the blend's win a one-year artifact?

The main decision analysis reports one test window (the last 365 days).
A fair challenge asks whether the headline — the blend of this repo's
model with the grid operators' published forecast beats that forecast
alone — holds across years, not just on the window it was reported on.

This script re-runs the same design on rolling calendar-year origins
(2023, 2024, 2025, 2026-to-date), with one protocol difference per year
and none in method: every feature obeys the day-ahead cutoff; the blend
weight w* is fit OUT OF SAMPLE on the 90 days before each origin (using
a model trained only on pre-validation data) and then frozen; the final
models train on everything before the origin, exactly as the main
analysis does.

Stated limits (not hidden):
- The weather model needs at least ~1 year of forecast-weather training;
  the free GFS previous-runs archive starts 2022-10, so origin 2023 gets
  no weather variant.
- 2026 is the year to date (partial), and the main analysis's flagship
  window (last 365 days) remains the headline; this check tests the
  direction of the result across independent years.

Output: reports/rolling_origin_check_<date>.md
"""
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decision_analysis as da  # noqa: E402  (reuse loader, features, constants)

YEARS = [2023, 2024, 2025, 2026]
VAL_DAYS = 90
# Set REPORT_DATE to regenerate a committed report under its original date.
RUN_DATE = os.getenv("REPORT_DATE", date.today().isoformat())
REPORT = f"reports/rolling_origin_check_{RUN_DATE}.md"


def w_star_on_validation(val_pred, val_tso, val_actual):
    """Blend weight minimising validation MAE, fit out of sample, then frozen."""
    ok = ~(np.isnan(val_pred) | np.isnan(val_tso) | np.isnan(val_actual))
    p, t, y = val_pred[ok], val_tso[ok], val_actual[ok]
    grid = np.linspace(0, 1, 101)
    maes = [np.abs(y - (w * p + (1 - w) * t)).mean() for w in grid]
    return float(grid[int(np.argmin(maes))])


def score(frame, col, denom):
    """Volume at risk = |error| x |price|: negative prices must not reward an
    error. Signed cash stays out of the ranking — see decision_analysis.py's
    metric note."""
    err = (frame.consumption_mwh - frame[col]).abs()
    cost = err * frame.price_eur_mwh.abs()
    return err.dropna().mean(), cost.dropna().sum() / max(denom, 1), int(err.notna().sum())


def signed_cash(frame, col):
    """Signed cash = error x price, summed — context only, never the ranking
    metric (the main report shows why it flatters over-forecasting)."""
    return ((frame.consumption_mwh - frame[col]) * frame.price_eur_mwh).dropna().sum()


def main():
    df, _ = da.add_features(da.load_joined())
    base = df.dropna(subset=da.BASE_FEATURES).reset_index(drop=True)
    wx = df.dropna(subset=da.WX_FEATURES).reset_index(drop=True)
    print(f"base rows {len(base)}, weather rows {len(wx)}")

    # main-analysis eval window, mirrored from decision_analysis.py (identical
    # base/weather timestamps, last TEST_DAYS): its negative-price share is
    # computed here, never hard-coded into the report
    cut = base.timestamp.max() - pd.Timedelta(days=da.TEST_DAYS)
    ev_ts = pd.Index(sorted(set(base[base.timestamp >= cut].timestamp) & set(wx[wx.timestamp >= cut].timestamp)))
    neg_share = (base[base.timestamp.isin(ev_ts)].price_eur_mwh < 0).mean()
    print(f"main window: {len(ev_ts)} h, negative-price share {neg_share:.1%}")

    out_rows = []
    signed_rows = {}
    for year in YEARS:
        start = pd.Timestamp(f"{year}-01-01", tz="Europe/Berlin")
        end = pd.Timestamp(f"{year + 1}-01-01", tz="Europe/Berlin")
        val_start = start - pd.Timedelta(days=VAL_DAYS)

        # --- out-of-sample validation models (for the blend weight only) ---
        base_pre_val = base[base.timestamp < val_start]
        base_val = base[(base.timestamp >= val_start) & (base.timestamp < start)].copy()
        rf_val = RandomForestRegressor(n_estimators=120, max_depth=14, n_jobs=-1, random_state=42)
        rf_val.fit(base_pre_val[da.BASE_FEATURES], base_pre_val.consumption_mwh)
        base_val["rf"] = rf_val.predict(base_val[da.BASE_FEATURES])
        w_base = w_star_on_validation(base_val.rf.to_numpy(), base_val.forecast_mwh.to_numpy(), base_val.consumption_mwh.to_numpy())

        wx_val, w_wx = None, None
        wx_pre_val = wx[wx.timestamp < val_start]
        if len(wx_pre_val) > 365 * 24:  # weather variant needs >= ~1y training
            wx_v = wx[(wx.timestamp >= val_start) & (wx.timestamp < start)].copy()
            gbm_val = HistGradientBoostingRegressor(random_state=42)
            gbm_val.fit(wx_pre_val[da.WX_FEATURES], wx_pre_val.consumption_mwh)
            wx_v["gbm"] = gbm_val.predict(wx_v[da.WX_FEATURES])
            w_wx = w_star_on_validation(wx_v.gbm.to_numpy(), wx_v.forecast_mwh.to_numpy(), wx_v.consumption_mwh.to_numpy())

        # --- final models: trained on everything before the origin ---
        base_train = base[base.timestamp < start]
        rf = RandomForestRegressor(n_estimators=120, max_depth=14, n_jobs=-1, random_state=42)
        rf.fit(base_train[da.BASE_FEATURES], base_train.consumption_mwh)

        test = base[(base.timestamp >= start) & (base.timestamp < end)].copy()
        test["rf"] = rf.predict(test[da.BASE_FEATURES])
        test["naive"] = test.lag_168
        test["base_blend"] = w_base * test.rf + (1 - w_base) * test.forecast_mwh

        wx_test = None
        wx_train = wx[wx.timestamp < start]
        if len(wx_train) > 365 * 24:
            gbm = HistGradientBoostingRegressor(random_state=42)
            gbm.fit(wx_train[da.WX_FEATURES], wx_train.consumption_mwh)
            wx_test = wx[(wx.timestamp >= start) & (wx.timestamp < end)].copy()
            wx_test["gbm"] = gbm.predict(wx_test[da.WX_FEATURES])
            wx_test["wx_blend"] = w_wx * wx_test.gbm + (1 - w_wx) * wx_test.forecast_mwh

        denom = test.rf.sum()
        tso_mae, tso_per, tso_h = score(test, "forecast_mwh", denom)
        # like-for-like for weather rows: score them (and their operator
        # reference) on the SAME covered hours, with the matched denominator
        # (the base model's schedule over exactly those hours)
        ref_wx_mae = ref_wx_per = denom_wx = None
        if wx_test is not None:
            denom_wx = test.loc[test.timestamp.isin(wx_test.timestamp), "rf"].sum()
            ref_wx_mae, ref_wx_per, ref_wx_h = score(wx_test, "forecast_mwh", denom_wx)
            signed_rows[year] = (
                signed_cash(wx_test, "forecast_mwh") / max(denom_wx, 1),
                signed_cash(wx_test, "wx_blend") / max(denom_wx, 1),
            )
        rows = [
            ("Naive (floor)", test, "naive", denom, tso_mae, tso_per),
            ("Grid operators' forecast (SMARD 411)", test, "forecast_mwh", denom, tso_mae, tso_per),
            ("Repo base model (calendar+history)", test, "rf", denom, tso_mae, tso_per),
            ("Blend: base model + operators' forecast", test, "base_blend", denom, tso_mae, tso_per),
        ]
        if wx_test is not None:
            rows += [
                ("Repo weather model", wx_test, "gbm", denom_wx, ref_wx_mae, ref_wx_per),
                ("Blend: weather model + operators' forecast", wx_test, "wx_blend", denom_wx, ref_wx_mae, ref_wx_per),
            ]
        print(f"--- origin {year} (w* base {w_base:.2f}, w* weather {w_wx if w_wx is None else round(w_wx, 2)})")
        for label, frame, col, d, r_mae, r_per in rows:
            mae, per_mwh, hours = score(frame, col, d)
            out_rows.append({
                "year": year, "forecaster": label, "mae": mae, "per_mwh": per_mwh,
                "hours": hours, "ref_mae": r_mae, "ref_per_mwh": r_per,
            })
            print(f"  {label:48s} MAE {mae:7,.0f}  EUR/MWh {per_mwh:.4f}  ({hours} h)")

    res = pd.DataFrame(out_rows)

    lines = []
    a = lines.append
    a(f"# Rolling-origin robustness check — generated {RUN_DATE} by scripts/rolling_origin_check.py")
    a("")
    a("Question: does the main analysis's headline — the blend of the repo's")
    a("model with the grid operators' published forecast (SMARD 411) beats that")
    a("forecast alone — hold across independent years, or is it a one-window")
    a("artifact? Same features, same day-ahead cutoff, same seeds, blend weight")
    a("fit out of sample on the 90 days before each origin and frozen.")
    a("")
    a("Metric: volume at risk = |schedule error| x |day-ahead price| — negative")
    a(f"prices must not reward an error ({neg_share:.1%} of the main window's")
    a(f"{len(ev_ts):,} hours are negative, computed on the mirrored eval frame);")
    a("signed cash is reported in the main report as context only.")
    a("")
    a("| Origin | Forecaster | MAE (MWh/h) | Volume at risk per MWh scheduled | Improvement vs the operator's forecast on the SAME hours (+ = better) | Hours |")
    a("|---|---|---:|---:|---:|---:|")
    for row in out_rows:
        if row["forecaster"].startswith("Grid operators'"):
            tag = "—"
        else:
            mae_gap = (row["ref_mae"] - row["mae"]) / row["ref_mae"]
            cost_gap = (row["ref_per_mwh"] - row["per_mwh"]) / row["ref_per_mwh"]
            tag = f"MAE {mae_gap:+.1%} / risk {cost_gap:+.1%}"
        a(f"| {row['year']} | {row['forecaster']} | {row['mae']:,.0f} | EUR {row['per_mwh']:.4f} | {tag} | {row['hours']} |")
    a("")
    a("Stated limits: 2023 has no weather variant (the free GFS previous-runs")
    a("archive starts 2022-10 — under a year of training); 2026 is the year to")
    a("date; per-year denominators differ (each year's base-model scheduled")
    a("volume), so compare within a year, not across. Weather-variant rows are")
    a("scored like-for-like: against the operator's forecast on the SAME covered")
    a("hours with the matched denominator. The GFS archive gap (Jan 1-19 2024,")
    a("445 h, all eight cities) leaves that origin's weather rows 8,339 of")
    a("8,784 hours — the comparison is exact on those hours.")
    a("")
    a("Reading (the claim is sized to what this shows):")
    for blend_label in ("Blend: base model + operators' forecast", "Blend: weather model + operators' forecast"):
        sub = res[res.forecaster == blend_label]
        if len(sub):
            wins = sum(1 for _, r in sub.iterrows() if r.per_mwh < r.ref_per_mwh)
            a(f"- {blend_label}: less volume at risk per MWh scheduled than the operators' forecast (on the same hours) in {wins}/{len(sub)} origin years.")
    ops_ahead = {y: v for y, v in signed_rows.items() if v[0] < v[1]}
    if ops_ahead:
        per_year = "; ".join(
            f"{y}: operators EUR {v[0]:.2f} vs blend EUR {v[1]:.2f}"
            for y, v in sorted(ops_ahead.items())
        )
        a("- On signed cash (context only, never the ranking metric) the operators'")
        a(f"  forecast also ranks ahead of the weather blend in {', '.join(str(y) for y in sorted(ops_ahead))}")
        a(f"  ({per_year} per MWh scheduled); volume at risk stays the ranking metric.")
    a("- The per-year direction, not any single year, is the robustness claim;")
    a("  the flagship numbers remain those of the last-365-day window in")
    a("  reports/decision_analysis_" + RUN_DATE + ".md.")
    os.makedirs("reports", exist_ok=True)
    with open(REPORT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Report written: {REPORT}")


if __name__ == "__main__":
    main()
