"""Unit tests for src/metrics.py, on synthetic data (no database needed)."""
import numpy as np
import pandas as pd
import pytest

from src.metrics import gini, gini_drop, gini_trend, ks, weekly_gini

rng = np.random.default_rng(0)


def make_data(n=20_000, default_rate=0.05):
    y = (rng.random(n) < default_rate).astype(int)
    return y, rng.random(n)


def test_gini_perfect_inverted_random():
    y, random_score = make_data()
    assert gini(y, y) == pytest.approx(1.0)              # perfect ranking
    assert gini(y, -y) == pytest.approx(-1.0)            # perfectly inverted
    assert gini(y, random_score) == pytest.approx(0.0, abs=0.05)  # random


def test_ks_bounds():
    y, random_score = make_data()
    assert ks(y, y) == pytest.approx(1.0)
    assert ks(y, random_score) == pytest.approx(0.0, abs=0.05)
    informative = y + rng.normal(0, 1, len(y))
    assert 0.0 <= ks(y, informative) <= 1.0


def test_one_class_raises():
    with pytest.raises(ValueError):
        gini(np.zeros(10), np.arange(10))


def test_weekly_gini_skips_low_default_and_single_class_weeks():
    week0 = np.r_[np.ones(100), np.zeros(900)]   # 100 defaults -> used
    week1 = np.r_[np.ones(10), np.zeros(990)]    # 10 defaults  -> not used
    week2 = np.zeros(1000)                       # no defaults  -> gini NaN, not used
    y = np.r_[week0, week1, week2]
    weeks = np.repeat([0, 1, 2], 1000)
    result = weekly_gini(y, y, weeks).set_index("week")

    assert result.loc[0, "used"] and result.loc[0, "gini"] == pytest.approx(1.0)
    assert not result.loc[1, "used"] and result.loc[1, "n_defaults"] == 10
    assert not result.loc[2, "used"] and np.isnan(result.loc[2, "gini"])


def test_trend_recovers_known_slope_and_ignores_unused_weeks():
    weeks = np.arange(40)
    weekly = pd.DataFrame({"week": weeks,
                           "gini": 0.60 - 0.002 * weeks + rng.normal(0, 0.01, 40),
                           "used": True})
    weekly.loc[5, ["gini", "used"]] = [-5.0, False]   # absurd value in an unused week
    trend = gini_trend(weekly)
    assert trend["slope"] == pytest.approx(-0.002, abs=0.0005)
    assert trend["residual_std"] == pytest.approx(0.01, abs=0.005)
    assert trend["n_weeks"] == 39


def test_gini_drop():
    assert gini_drop(0.60, 0.54) == pytest.approx(0.10)
    assert gini_drop(0.60, 0.66) == pytest.approx(-0.10)