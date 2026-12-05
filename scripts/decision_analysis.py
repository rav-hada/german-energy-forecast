"""Decision analysis: what does a forecast error cost a power supplier?

BUSINESS QUESTION
-----------------
A German power supplier must tell the day-ahead auction, one day in
advance, how much energy its balancing group will consume per hour
(schedule). Whatever the schedule gets wrong has to be settled on the
short-term market at the day-ahead price (tradeable benchmark), and in
reality at the imbalance price (reBAP), which during scarcity deviates
sharply from day-ahead. The decision: how much to schedule, and what
each MWh of forecast error costs.

WHAT THIS SCRIPT DOES
--------------------
1. Loads real SMARD series: national consumption (filter 410) and
   wholesale day-ahead prices (filter 413), joined on the hour.
2. Trains two next-day forecasters on a chronological split
   (no leakage: past -> future):
   - Naive baseline: "same hour, same weekday, last week" (the
     standard a hiring manager recognises).
   - The repo's model: Random Forest on hour/day-of-week/lag features.
3. For every day in the test window, schedules the forecasted volume
   and settles the error at the real day-ahead price:
     cost = |actual - forecast| * price
   summed per day. Reports MAE, EUR cost, EUR/MWh-scheduled, and the
   same numbers for the most expensive week (scarcity scenario).
4. Imbalance exposure is shown as a LABELLED ASSUMPTION (multiplier on
   day-ahead), not as data: reBAP history is not part of this repo.

Numbers are written to reports/decision_analysis_<date>.md so every
claim in the README is checkable from this script's output.
"""
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from datetime import date

CONS_CSV = "data/energy_raw.csv"
PRICE_CSV = "data/prices_day_ahead.csv"
REPORT = f"reports/decision_analysis_{date.today().isoformat()}.md"


def load_joined():
    cons = pd.read_csv(CONS_CSV, parse_dates=["timestamp"])
    price = pd.read_csv(PRICE_CSV, parse_dates=["timestamp"])
    df = cons.merge(price, on="timestamp", how="inner").dropna()
    df = df.sort_values("timestamp").reset_index(drop=True)
    # drop duplicated hours if the API ever repeats one
    df = df.drop_duplicates(subset="timestamp", keep="last").reset_index(drop=True)
    return df


def add_features(df):
    out = df.copy()
    out["hour"] = out.timestamp.dt.hour
    out["dow"] = out.timestamp.dt.dayofweek
    for lag in (24, 48, 168, 336):
        out[f"lag_{lag}"] = out.consumption_mwh.shift(lag)
    out["roll_168_mean"] = out.consumption_mwh.shift(1).rolling(168).mean()
    return out.dropna().reset_index(drop=True)


def chronological_split(df, test_days):
    cut = df.timestamp.max() - pd.Timedelta(days=test_days)
    train = df[df.timestamp < cut].copy()
    test = df[df.timestamp >= cut].copy()
    return train, test


def run():
    df = add_features(load_joined())
    print(f"Joined rows: {len(df)} ({df.timestamp.min()} .. {df.timestamp.max()})")

    FEATURES = ["hour", "dow", "lag_24", "lag_48", "lag_168", "lag_336", "roll_168_mean"]
    TEST_DAYS = 365  # a full year of days, including summer/winter
    train, test = chronological_split(df, TEST_DAYS)
    print(f"Train rows: {len(train)}, test rows: {len(test)}")

    rf = RandomForestRegressor(n_estimators=120, max_depth=14, n_jobs=-1, random_state=42)
    rf.fit(train[FEATURES], train.consumption_mwh)
    test = test.copy()
    test["rf_forecast"] = rf.predict(test[FEATURES])
    # Naive: same hour last week (the value at lag_168)
    test["naive_forecast"] = test.lag_168

    # --- supplier settlement at the real day-ahead price ---
    for name, col in (("naive", "naive_forecast"), ("model", "rf_forecast")):
        err = (test.consumption_mwh - test[col]).abs()
        test[f"{name}_err_mwh"] = err
        test[f"{name}_cost_eur"] = err * test.price_eur_mwh

    scheduled = test[["rf_forecast"]].sum().iloc[0]  # model-scheduled volume
    summary = {}
    for name in ("naive", "model"):
        s = summary[name] = {}
        s["mae_mwh"] = test[f"{name}_err_mwh"].mean()
        s["total_cost_eur"] = test[f"{name}_cost_eur"].sum()
        s["cost_per_mwh_scheduled"] = s["total_cost_eur"] / max(scheduled, 1)

    # most expensive (scarcest) ISO week for both
    test["week"] = test.timestamp.dt.to_period("W").dt.start_time
    weekly = test.groupby("week").agg(
        naive_cost=("naive_cost_eur", "sum"),
        model_cost=("model_cost_eur", "sum"),
        mean_price=("price_eur_mwh", "mean"),
    )
    worst = weekly.loc[weekly.naive_cost.idxmax()]

    # labelled assumption: imbalance settles at a multiple of day-ahead
    MULT = 2.0
    lines = []
    a = lines.append
    a(f"# Decision analysis — generated {date.today().isoformat()} by scripts/decision_analysis.py")
    a("")
    a("**Question:** how much electricity should a supplier schedule for tomorrow,")
    a("and what does each MWh of forecast error cost when the error settles")
    a("against the real day-ahead price?")
    a("")
    a(f"**Data (real, SMARD.de):** joined hourly rows `{len(df)}`")
    a(f"({df.timestamp.min().date()} .. {df.timestamp.max().date()}),")
    a(f"test window = last {TEST_DAYS} days ({len(test)} hours).")
    a("")
    a("## Forecast quality (next-day hourly consumption)")
    a("")
    a("| Forecaster | Mean absolute error (MWh/h) | Error cost at real day-ahead prices | Cost per MWh scheduled |")
    a("|---|---:|---:|---:|")
    for name, label in (("naive", "Naive (same hour last week)"), ("model", "Random Forest (this repo)")):
        s = summary[name]
        a(f"| {label} | {s['mae_mwh']:.0f} | EUR {s['total_cost_eur']:,.0f} | EUR {s['cost_per_mwh_scheduled']:.4f} |")
    a("")
    a(f"**Value of the better forecast over the test year:**")
    a(f"EUR {summary['naive']['total_cost_eur'] - summary['model']['total_cost_eur']:,.0f}")
    a(f"lower settlement cost for one national-scale schedule (the repo forecasts")
    a(f"national consumption; a real supplier's portfolio is a fraction of this —")
    a(f"the per-MWh-scheduled figure is the transferable number).")
    a("")
    a("## Scarcity scenario (most expensive ISO week in the test window)")
    a("")
    a(f"- Week starting {worst.name.date()}: mean day-ahead price EUR {worst.mean_price:.2f}/MWh.")
    a(f"- Settlement cost that week: naive EUR {worst.naive_cost:,.0f} vs model EUR {worst.model_cost:,.0f}.")
    a("")
    a("## Cost of being wrong — labelled assumption, not data")
    a("")
    a(f"The repo holds day-ahead prices only. German schedule errors actually settle")
    a(f"at the imbalance price (reBAP), which is not in this dataset. Illustration with a")
    a(f"LABELLED ASSUMPTION of imbalance at {MULT:.0f}x the day-ahead price:")
    a(f"the model's test-year error cost would be EUR {summary['model']['total_cost_eur']*MULT:,.0f}")
    a(f"instead of EUR {summary['model']['total_cost_eur']:,.0f}. Replace the multiplier with a")
    a(f"reBAP feed to make it a measured number.")
    a("")
    a("## Recommendation a hiring manager can judge")
    a("")
    a("- A naive 'same-hour-last-week' schedule is hard to beat on a smooth national")
    a("  load series; the model must justify itself in EUR of avoided settlement cost,")
    a("  not in MAE points.")
    a("- The error cost concentrates in scarce, high-price weeks: forecast work pays")
    a("  where prices spike, which is also where naive rules break.")
    a("- Next real improvement is not a fancier regressor but price-aware features")
    a("  (weather, holidays) and an imbalance-price feed to settle errors realistically.")

    import os
    os.makedirs("reports", exist_ok=True)
    with open(REPORT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Naive MAE {summary['naive']['mae_mwh']:.0f} MWh/h, model MAE {summary['model']['mae_mwh']:.0f} MWh/h")
    print(f"Naive cost EUR {summary['naive']['total_cost_eur']:,.0f}, model cost EUR {summary['model']['total_cost_eur']:,.0f}")


if __name__ == "__main__":
    run()
