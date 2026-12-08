import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import decision_analysis as da


# ---------------------------------------------------------------------------
# 1. Settlement metric pinning (negative-price defect guard)
# ---------------------------------------------------------------------------

def test_volume_at_risk_never_rewards_errors_at_negative_prices():
    """Errors during negative-price hours must add positive volume at risk, never subtract."""
    df = pd.DataFrame(
        {
            "consumption_mwh": [50_000.0, 50_000.0],
            "price_eur_mwh": [-100.0, 100.0],
            "pred": [49_000.0, 51_000.0],  # +1,000 MWh error at -100, -1,000 MWh error at +100
        }
    )
    row = da.main_table_row("test", df, "pred", scheduled=100_000.0)

    # Both hours have |error| = 1,000 and |price| = 100 -> 100,000 each = 200,000 total
    assert row["cost"] == pytest.approx(200_000.0)
    assert row["per_mwh"] == pytest.approx(2.0)
    assert row["mae"] == pytest.approx(1_000.0)
    assert row["hours"] == 2
    # Signed cash is separate context: (50k-49k)*(-100) + (50k-51k)*(+100) = -200,000
    assert row["signed"] == pytest.approx(-200_000.0)


def test_volume_at_risk_symmetric_for_over_and_under_forecast():
    """Over-forecasting and under-forecasting by the same MWh incur equal volume at risk."""
    df = pd.DataFrame(
        {
            "consumption_mwh": [50_000.0, 50_000.0],
            "price_eur_mwh": [80.0, -40.0],
            "under": [48_000.0, 48_000.0],
            "over": [52_000.0, 52_000.0],
        }
    )
    r_under = da.main_table_row("under", df, "under", scheduled=100_000.0)
    r_over = da.main_table_row("over", df, "over", scheduled=100_000.0)

    assert r_under["cost"] == pytest.approx(r_over["cost"])
    assert r_under["cost"] == pytest.approx(2_000.0 * (80.0 + 40.0))
    assert r_under["signed"] == pytest.approx(-r_over["signed"])


# ---------------------------------------------------------------------------
# 2. Per-row day-ahead publication-cutoff leakage guard (D-1 07:00 boundary)
# ---------------------------------------------------------------------------

def _synthetic_hourly_frame():
    """Build a 3-week Europe/Berlin hourly series spanning the Oct 2026 DST fall-back."""
    ts = pd.date_range("2026-10-10 00:00", "2026-10-31 23:00", freq="h", tz="Europe/Berlin")
    n = len(ts)
    rng = np.random.default_rng(7)
    return pd.DataFrame(
        {
            "timestamp": ts,
            "consumption_mwh": 50_000.0 + rng.normal(0, 500, n),
            "price_eur_mwh": 80.0 + rng.normal(0, 15, n),
            "forecast_mwh": 50_000.0 + rng.normal(0, 400, n),
            "temp_fc_c": 10.0 + rng.normal(0, 2, n),
            "temp_act_c": 10.0 + rng.normal(0, 2, n),
        }
    )


def test_add_features_enforces_d_minus_1_07_00_publication_cutoff():
    """Perturbing actuals after D-1 07:00 must NOT change any deployable feature on day D;
    perturbing D-1 07:00 itself MUST change recent_known_mean (proving the test is non-vacuous)."""
    base_df = _synthetic_hourly_frame()
    feat_base, _ = da.add_features(base_df)

    target_day = pd.Timestamp("2026-10-28", tz="Europe/Berlin")
    cutoff_ts = target_day - pd.Timedelta(hours=17)  # D-1 07:00 Berlin (2026-10-27 07:00)

    # 1. Perturb ALL actuals strictly AFTER D-1 07:00 (i.e. D-1 08:00 through end of D and beyond)
    perturbed_after = base_df.copy()
    mask_after = perturbed_after["timestamp"] > cutoff_ts
    perturbed_after.loc[mask_after, "consumption_mwh"] += 99_999.0
    perturbed_after.loc[mask_after, "temp_act_c"] += 50.0
    feat_after, _ = da.add_features(perturbed_after)

    mask_target = feat_base["timestamp"].dt.normalize() == target_day
    assert int(mask_target.sum()) == 24
    for col in da.WX_FEATURES:
        np.testing.assert_allclose(
            feat_base.loc[mask_target, col].to_numpy(),
            feat_after.loc[mask_target, col].to_numpy(),
            err_msg=f"Leakage detected in deployable feature '{col}' after D-1 07:00 cutoff",
        )

    # 2. Positive control: perturbing D-1 07:00 (just inside the cutoff) MUST shift recent_known_mean
    perturbed_at = base_df.copy()
    mask_at = perturbed_at["timestamp"] == cutoff_ts
    assert int(mask_at.sum()) == 1
    perturbed_at.loc[mask_at, "consumption_mwh"] += 24_000.0
    feat_at, _ = da.add_features(perturbed_at)

    diff = feat_at.loc[mask_target, "recent_known_mean"].to_numpy() - feat_base.loc[mask_target, "recent_known_mean"].to_numpy()
    np.testing.assert_allclose(diff, 1_000.0, rtol=1e-6)


def test_with_oracle_features_swaps_without_mutating_input():
    """Oracle feature swap must use ERA5 temp_act_c and leave the original DataFrame untouched."""
    base_df = _synthetic_hourly_frame()
    feat, _ = da.add_features(base_df)
    orig_fc = feat["temp_fc"].copy()

    oracle = da.with_oracle_features(feat)
    np.testing.assert_allclose(oracle["temp_fc"].to_numpy(), feat["temp_act_c"].to_numpy())
    np.testing.assert_allclose(feat["temp_fc"].to_numpy(), orig_fc.to_numpy())


# ---------------------------------------------------------------------------
# 3. DST fall-back 25-hour preservation across all committed CSVs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "rel_path",
    [
        "data/consumption_gridload.csv",
        "data/prices_day_ahead.csv",
        "data/smard_forecast.csv",
        "data/weather_forecast.csv",
        "data/weather_actuals.csv",
    ],
)
def test_committed_csv_preserves_25_hours_on_dst_fallback_day(rel_path):
    """Autumn DST fall-back day (2026-10-25 Europe/Berlin) must retain all 25 hours,
    including both +02:00 and +01:00 02:00 timestamps."""
    df = da._read_tz(REPO_ROOT / rel_path)
    day_rows = df[df["timestamp"].dt.strftime("%Y-%m-%d") == "2026-10-25"]
    assert len(day_rows) == 25, f"{rel_path}: expected 25 rows on 2026-10-25, got {len(day_rows)}"

    two_am = day_rows[day_rows["timestamp"].dt.hour == 2]
    assert len(two_am) == 2, f"{rel_path}: expected two 02:00 rows on DST fall-back day"
    offsets = sorted(ts.utcoffset().total_seconds() / 3600 for ts in two_am["timestamp"])
    assert offsets == [1.0, 2.0]


# ---------------------------------------------------------------------------
# 4. Federal holiday computus check
# ---------------------------------------------------------------------------

def test_federal_holidays_known_dates():
    """Anonymous Gregorian computus produces the 9 German federal public holidays per year."""
    assert da.easter_sunday(2025) == date(2025, 4, 20)
    assert da.easter_sunday(2026) == date(2026, 4, 5)

    hols_2026 = da.federal_holidays([2026])
    assert len(hols_2026) == 9
    assert {date(2026, 1, 1), date(2026, 4, 3), date(2026, 4, 6), date(2026, 5, 1), date(2026, 10, 3), date(2026, 12, 25), date(2026, 12, 26)} <= hols_2026


# ---------------------------------------------------------------------------
# 5. README-vs-report headline figure pinning (anti-drift check)
# ---------------------------------------------------------------------------

def test_readme_headline_figures_match_committed_reports():
    """Every key headline figure in README.md must match the committed decision and rolling reports."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    report = (REPO_ROOT / "reports/decision_analysis_2026-12-05.md").read_text(encoding="utf-8")
    rolling = (REPO_ROOT / "reports/rolling_origin_check_2026-12-05.md").read_text(encoding="utf-8")

    # Parse per-MWh volume-at-risk numbers from the main answer table in decision_analysis_2026-12-05.md
    row_patterns = {
        "Naive": r"\| Naive:.*?\| ([\d,]+) \| EUR ([\d,]+) \| EUR ([\d.]+) \|",
        "SMARD": r"\| Grid operators' published forecast.*?\| ([\d,]+) \| EUR ([\d,]+) \| EUR ([\d.]+) \|",
        "Base": r"\| Repo model, calendar\+history.*?\| ([\d,]+) \| EUR ([\d,]+) \| EUR ([\d.]+) \|",
        "Weather": r"\| Repo model \+ day-ahead weather \| ([\d,]+) \| EUR ([\d,]+) \| EUR ([\d.]+) \|",
        "Blend": r"\| Blend: repo weather model \+ SMARD.*?\| ([\d,]+) \| EUR ([\d,]+) \| EUR ([\d.]+) \|",
        "Oracle": r"\| ORACLE: weather model with perfect weather.*?\| ([\d,]+) \| EUR ([\d,]+) \| EUR ([\d.]+) \|",
    }
    for name, pat in row_patterns.items():
        m = re.search(pat, report)
        assert m, f"Could not parse {name} row from committed report"
        mae_str, cost_str, per_mwh_str = m.groups()
        per_mwh_2dp = f"EUR {float(per_mwh_str):.2f}"
        assert mae_str in readme, f"MAE {mae_str} for {name} missing from README.md"
        assert per_mwh_2dp in readme, f"Per-MWh {per_mwh_2dp} for {name} missing from README.md"

    # Wording consistency check: the overly strong "must live in what is NOT temperature" claim stays retired
    assert "must live in what is NOT temperature" not in report
    assert "shows that residual is not temperature" not in readme

    # Weather forecast proof and 445-hour 2024 GFS archive gap match reports
    assert "0.90 C" in report and "0.90 C" in readme
    assert "0.9908" in report and "0.9908" in readme
    assert "445" in rolling and "445-hour" in readme
