import importlib
import os
import re
import sys
import time
import types
from datetime import date, timezone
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


def test_fetch_energy_data_writes_25_distinct_naive_utc_hours_under_berlin_tz(monkeypatch):
    """fetch_energy_data.py must emit 25 distinct naive UTC timestamps on a 25-hour DST
    fall-back day even when the host machine's local timezone is Europe/Berlin."""
    prev_tz = os.environ.get("TZ")
    monkeypatch.setenv("TZ", "Europe/Berlin")
    if hasattr(time, "tzset"):
        time.tzset()

    try:
        berlin_day = pd.date_range("2026-10-25 00:00", "2026-10-25 23:00", freq="h", tz="Europe/Berlin")
        assert len(berlin_day) == 25
        series = [[int(ts.timestamp() * 1000), 50_000.0 + i] for i, ts in enumerate(berlin_day)]

        class _FakeResp:
            def __init__(self, payload):
                self.status_code = 200
                self._payload = payload

            def json(self):
                return self._payload

        def _fake_get(url):
            if "index_" in url:
                return _FakeResp({"timestamps": [series[0][0]]})
            return _FakeResp({"series": series})

        captured = {}

        def _fake_to_sql(self, name, con, if_exists, index):
            captured["table"] = name
            captured["df"] = self.copy()

        monkeypatch.setitem(
            sys.modules,
            "sqlalchemy",
            types.SimpleNamespace(create_engine=lambda conn_str: object()),
        )
        sys.modules.pop("fetch_energy_data", None)
        fed = importlib.import_module("fetch_energy_data")
        monkeypatch.setattr(fed.requests, "get", _fake_get)
        monkeypatch.setattr(pd.DataFrame, "to_sql", _fake_to_sql)

        fed.fetch_data()

        df = captured["df"]
        assert captured["table"] == "energy_raw"
        assert len(df) == 25
        assert df["timestamp"].nunique() == 25
        expected_utc_naive = [ts.tz_convert(timezone.utc).tz_localize(None).to_pydatetime() for ts in berlin_day]
        actual_ts = [ts.to_pydatetime() for ts in df["timestamp"]]
        assert all(ts.tzinfo is None for ts in actual_ts)
        assert actual_ts == expected_utc_naive
    finally:
        if prev_tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = prev_tz
        if hasattr(time, "tzset"):
            time.tzset()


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

def _strip_md(cell: str) -> str:
    return cell.replace("**", "").strip()


def _parse_markdown_table(text: str, header_prefix: str) -> list[list[str]]:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(header_prefix)), None)
    assert start is not None, f"Could not find table header starting with {header_prefix!r}"
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append([_strip_md(c) for c in line.strip("|").split("|")])
    return rows


def test_readme_headline_figures_match_committed_reports():
    """Every figure in the README and docs/method.md must match the committed reports."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    method = (REPO_ROOT / "docs/method.md").read_text(encoding="utf-8")
    report = (REPO_ROOT / "reports/decision_analysis_2026-12-18.md").read_text(encoding="utf-8")
    rolling = (REPO_ROOT / "reports/rolling_origin_check_2026-12-18.md").read_text(encoding="utf-8")

    # 1. Compare every row of the README answer table (MAE, Volume at risk, Per MWh) against the report
    report_rows = _parse_markdown_table(report, "| Forecaster | MAE (MWh/h) | Volume at risk |")
    readme_rows = _parse_markdown_table(readme, "| Forecaster | MAE (MWh/h) | Volume at risk |")

    row_keys = [
        ("Naive", "Naive:", "Naive:"),
        ("SMARD", "Grid operators' published forecast", "Grid operators' published day-ahead forecast"),
        ("Base", "Repo model, calendar+history", "Calendar + history only"),
        ("Weather", "Repo model + day-ahead weather", "Free public weather model"),
        ("Blend", "Blend: repo weather model + SMARD", "Blend: weather model + operators' forecast"),
        ("Oracle", "ORACLE: weather model with perfect weather", "Oracle: perfect temperature hindsight"),
    ]
    assert len(report_rows) == len(row_keys)
    assert len(readme_rows) == len(row_keys)

    for label, rep_prefix, rd_prefix in row_keys:
        rep_row = next((r for r in report_rows if r[0].startswith(rep_prefix)), None)
        rd_row = next((r for r in readme_rows if r[0].startswith(rd_prefix)), None)
        assert rep_row is not None, f"Missing {label} row in decision report table"
        assert rd_row is not None, f"Missing {label} row in README table"

        rep_mae, rep_cost, rep_per_mwh = rep_row[1], rep_row[2], rep_row[3]
        cost_eur = int(rep_cost.replace("EUR", "").replace(",", "").strip())
        per_mwh_val = float(rep_per_mwh.replace("EUR", "").strip())

        expected_mae = rep_mae
        expected_total_bn = f"EUR {cost_eur / 1e9:.3f} bn"
        expected_per_mwh = f"EUR {per_mwh_val:.2f}"

        assert rd_row[1] == expected_mae, f"{label} MAE mismatch: README={rd_row[1]} vs report={expected_mae}"
        assert rd_row[2] == expected_total_bn, f"{label} total mismatch: README={rd_row[2]} vs report={expected_total_bn}"
        assert rd_row[3] == expected_per_mwh, f"{label} per-MWh mismatch: README={rd_row[3]} vs report={expected_per_mwh}"

    # 2. Compare worst-week figures (mean price, operator, blend, naive) in docs/method.md
    price_m = re.search(r"mean day-ahead price (EUR [\d.]+/MWh)", report)
    assert price_m, "Could not parse worst-week mean price from decision report"
    expected_wk_price = price_m.group(1)

    wk_rows = _parse_markdown_table(report, "| Forecaster | Volume at risk that week |")
    wk_by_name = {r[0]: int(r[1].replace("EUR", "").replace(",", "").strip()) for r in wk_rows}
    op_wk_key = "Grid operators' published forecast"
    expected_wk_op = f"EUR {wk_by_name[op_wk_key] / 1e6:.1f} m"
    expected_wk_blend = f"EUR {wk_by_name['Blend'] / 1e6:.1f} m"
    expected_wk_naive = f"EUR {wk_by_name['Naive'] / 1e6:.1f} m"

    week_m = re.search(
        r"mean day-ahead price (EUR [\d.]+/MWh)\) the operators' forecast did better: (EUR [\d.]+ m) at risk "
        r"against (EUR [\d.]+ m) for the blend and (EUR [\d.]+ m) for the naive forecast",
        method,
    )
    assert week_m, "Could not parse the winter-spike figures in docs/method.md"
    assert week_m.groups() == (expected_wk_price, expected_wk_op, expected_wk_blend, expected_wk_naive)

    # 3. Headline claims: the saving against the operators, in percent and in euros
    saving = re.search(r"EUR 4\.2658 vs EUR 4\.7786 \(([\d.]+)% lower\),\s+EUR ([\d,]+) lower volume at risk", report)
    assert saving, "Could not parse the blend's saving from the decision report"
    assert f"{saving.group(1)}% less money at risk" in readme
    assert f"EUR {int(saving.group(2).replace(',', '')) / 1e6:.0f}M" in readme

    # 4. Weather forecast proof and 445-hour 2024 GFS archive gap match reports
    assert "0.90 C" in report and "0.90 C" in method
    assert "0.9908" in report and "0.9908" in method
    assert "445" in rolling and "445-hour" in method

    # 5. Yearly improvements quoted in docs/method.md
    for year, kind, text in (("2023", "base", "2023 by"), ("2024", "weather", "2024 by"),
                             ("2025", "weather", "2025 by"), ("2026", "weather", "2026 to date by")):
        gain = re.search(rf"\| {year} \| Blend: {kind} model.*?risk \+([\d.]+)%", rolling).group(1)
        assert f"{text} {gain}%" in method, f"{year}: {gain}% missing from docs/method.md"


def test_committed_prices_are_day_ahead_prices():
    """Guards against saving another SMARD series as the day-ahead price."""
    import fetch_prices

    prices = da._read_tz(REPO_ROOT / "data/prices_day_ahead.csv").set_index("timestamp").price_eur_mwh
    fetch_prices.check_day_ahead(prices)
    # Published records of the German auction: the 2023 floor and the December 2024 spike.
    assert prices["2023"].min() == -500.0
    assert prices["2024"].max() == pytest.approx(936.28)
    with pytest.raises(ValueError):
        fetch_prices.check_day_ahead(pd.Series([45.0, 12273.41]))
