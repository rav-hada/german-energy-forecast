"""The ranges use only known hours, the statistics have known answers, and published numbers match."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reliability_check as rel


@pytest.fixture(scope="module")
def result():
    return rel.analyse(rel.load())


def toy(days=130, test_days=20):
    rng = np.random.default_rng(0)
    hours = pd.date_range("2025-03-31 00:00", periods=24 * days, freq="h", tz="Europe/Berlin")
    load = 50_000 + rng.normal(0, 1_000, len(hours))
    return pd.DataFrame({"timestamp": hours, "consumption_mwh": load, "blend_forecast": 50_000.0,
                         "forecast_mwh": 50_500.0, "price_eur_mwh": 80.0,
                         "window": np.where(np.arange(len(hours)) < 24 * (days - test_days), "validation", "test")})


def test_ranges_keep_their_promise_on_well_behaved_data():
    df = toy()
    width = rel.half_widths(df, 0.80)
    test = (df.window == "test").to_numpy()
    inside = np.abs(df.consumption_mwh - df.blend_forecast).to_numpy()[test] <= width[test]
    assert inside.mean() == pytest.approx(0.80, abs=0.05)


def test_ranges_ignore_everything_after_the_cutoff():
    df = toy()
    day = df[df.window == "test"].timestamp.dt.normalize().iloc[0]
    before = rel.half_widths(df, 0.80)
    late = df.timestamp > day - pd.Timedelta(hours=17)
    df.loc[late, "consumption_mwh"] += 30_000
    same_day = (df.timestamp.dt.normalize() == day).to_numpy()
    np.testing.assert_allclose(rel.half_widths(df, 0.80)[same_day], before[same_day])


def test_diebold_mariano_separates_a_real_gain_from_noise():
    noise = np.random.default_rng(1).normal(0, 1, 365)
    assert rel.diebold_mariano(noise - noise.mean() + 0.5)[1] < 0.001
    assert rel.diebold_mariano(noise - noise.mean())[1] == pytest.approx(1.0)


def test_report_matches_a_fresh_run(result):
    assert (ROOT / "reports" / "reliability.md").read_text(encoding="utf-8") == rel.render(result)


def test_readme_matches_the_reliability_report(result):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for level, x in result["ranges"].items():
        assert f"| {level:.0%} range | holds {x['coverage']:.1%} of hours, ± {x['width']:,.0f} MWh on average |" in readme
    assert f"cheaper on {result['better_days']:.0%} of {result['days']} days" in readme
    for month, name in (("2025-12", "December 2025"), ("2026-09", "September 2026")):
        assert f"{-result['monthly'].loc[month, 'saving']:.1%} more in {name}" in readme
    assert (result["monthly"].saving < 0).sum() == 2
    assert f"held only {result['ranges'][0.80]['worst']:.1%} of hours" in readme
