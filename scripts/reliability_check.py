"""How far can the blend be trusted: ranges, significance and month-by-month tracking.

Reads reports/hourly_forecasts.csv (made by decision_analysis.py) and writes
reports/reliability.md. Settings were fixed before the test year was scored:
  - the range for each hour comes from the blend's own misses at that hour of
    the day over the previous 90 days, using only hours published by 07:00 the
    day before (rolling conformal prediction)
  - significance: Diebold-Mariano test on daily cost differences, allowing for
    correlation over the following seven days
  - a month is flagged when the blend costs more than the operators' forecast
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
HOURLY = ROOT / "reports" / "hourly_forecasts.csv"
REPORT = ROOT / "reports" / "reliability.md"
HISTORY_DAYS = 90
LEVELS = (0.80, 0.95)


def load(path: Path = HOURLY) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert("Europe/Berlin")
    return df.dropna(subset=["blend_forecast", "forecast_mwh"]).sort_values("timestamp").reset_index(drop=True)


def half_widths(df: pd.DataFrame, level: float) -> np.ndarray:
    """Half the width of each hour's range, from misses known when the forecast is issued."""
    miss = (df.consumption_mwh - df.blend_forecast).abs().to_numpy()
    day = df.timestamp.dt.tz_localize(None).dt.normalize()
    clock = df.timestamp.dt.tz_localize(None)
    hour = df.timestamp.dt.hour.to_numpy()
    width = np.full(len(df), np.nan)
    for d in day[df.window == "test"].unique():
        cutoff = d - pd.Timedelta(hours=17)  # 07:00 the day before
        known = ((clock <= cutoff) & (clock > cutoff - pd.Timedelta(days=HISTORY_DAYS))).to_numpy()
        for row in np.flatnonzero((day == d).to_numpy()):
            past = np.sort(miss[known & (hour == hour[row])])
            rank = int(np.ceil((len(past) + 1) * level))
            if len(past) >= 30:
                width[row] = past[min(rank, len(past)) - 1]
    return width


def diebold_mariano(gain: np.ndarray, lags: int = 7) -> tuple[float, float]:
    """Statistic and two-sided p-value for a mean daily gain of zero (Newey-West variance)."""
    n, centred = len(gain), gain - gain.mean()
    variance = centred @ centred / n
    for lag in range(1, lags + 1):
        variance += 2 * (1 - lag / (lags + 1)) * (centred[lag:] @ centred[:-lag]) / n
    statistic = float(gain.mean() / np.sqrt(variance / n))
    return statistic, float(2 * norm.sf(abs(statistic)))


def analyse(df: pd.DataFrame) -> dict:
    test = df.window == "test"
    cost = pd.DataFrame({name: (df.consumption_mwh - df[col]).abs() * df.price_eur_mwh.abs()
                         for name, col in (("blend", "blend_forecast"), ("operators", "forecast_mwh"))})[test]
    ranges = {}
    miss = (df.consumption_mwh - df.blend_forecast).abs()
    for level in LEVELS:
        width = pd.Series(half_widths(df, level), index=df.index)
        usable = test & width.notna()
        inside = (miss <= width)[usable]
        monthly = inside.groupby(df.timestamp[usable].dt.strftime("%Y-%m")).mean()
        ranges[level] = {"hours": int(usable.sum()), "coverage": float(inside.mean()), "width": float(width[usable].mean()),
                         "share": float(width[usable].mean() / df.consumption_mwh[usable].mean()),
                         "worst_month": str(monthly.idxmin()), "worst": float(monthly.min())}
    daily = cost.groupby(df.timestamp[test].dt.date).sum()
    statistic, p_value = diebold_mariano((daily.operators - daily.blend).to_numpy())
    monthly = cost.groupby(df.timestamp[test].dt.strftime("%Y-%m")).sum()
    monthly["saving"] = 1 - monthly.blend / monthly.operators
    return {"ranges": ranges, "dm": statistic, "p": p_value, "days": len(daily),
            "better_days": float((daily.blend < daily.operators).mean()), "monthly": monthly}


def render(r: dict) -> str:
    lines = ["# Reliability of the blend", "",
             "Made by `scripts/reliability_check.py` from the same test year as the decision report.", "",
             "## Forecast ranges", "",
             "| Promised | Actual demand inside the range | Average range | Share of demand | Weakest month |",
             "|---|---:|---:|---:|---:|"]
    for level, x in r["ranges"].items():
        lines.append(f"| {level:.0%} | {x['coverage']:.1%} | ± {x['width']:,.0f} MWh | ± {x['share']:.1%} | {x['worst']:.1%} ({x['worst_month']}) |")
    lines += ["", f"Measured on {r['ranges'][LEVELS[0]]['hours']:,} hours.", "", "## Is the saving more than luck?", "",
              f"Over {r['days']} days, the blend costs less than the operators' forecast on {r['better_days']:.0%} of them. "
              f"Diebold-Mariano statistic {r['dm']:.2f}, p = {r['p']:.2g}.", "", "## Month by month", "",
              "| Month | Operators, EUR m | Blend, EUR m | Saving | Check |", "|---|---:|---:|---:|---|"]
    for month, x in r["monthly"].iterrows():
        lines.append(f"| {month} | {x.operators / 1e6:,.0f} | {x.blend / 1e6:,.0f} | {x.saving:+.1%} | {'ok' if x.saving > 0 else 'review'} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    REPORT.write_text(render(analyse(load())), encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
