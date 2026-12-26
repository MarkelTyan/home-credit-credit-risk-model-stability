"""Unit tests for src/metrics.py, on synthetic data (no database needed)."""
import numpy as np
import pandas as pd
import pytest

from src.metrics import (brier, brier_skill, gini, gini_drop, gini_trend, ks, pd_band_table,
                         pr_auc, profit_curve, psi, psi_table, weekly_gini)

rng = np.random.default_rng(0)


def make_data(n=20_000, default_rate=0.05):
    y = (rng.random(n) < default_rate).astype(int)
    return y, rng.random(n)

# ---------------------------------------------------------------- ranking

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

def test_pr_auc_perfect_and_random():
    y, random_score = make_data(default_rate=0.05)
    assert pr_auc(y, y) == pytest.approx(1.0)
    assert pr_auc(y, random_score) == pytest.approx(y.mean(), abs=0.01)   # random ~ default rate


# ---------------------------------------------------------------- stability over time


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

# ---------------------------------------------------------------- population stability

def test_psi_zero_for_identical_distributions():
    x = rng.normal(0, 1, 50_000)
    assert psi(x, x) == pytest.approx(0.0, abs=1e-12)
    assert psi(x, rng.normal(0, 1, 50_000)) < 0.01                 # same distribution, new sample


def test_psi_grows_with_the_shift():
    ref = rng.normal(0, 1, 50_000)
    small, large = psi(ref, rng.normal(0.1, 1, 50_000)), psi(ref, rng.normal(1.0, 1, 50_000))
    assert small < 0.1 < 0.25 < large


def test_psi_reference_deciles_and_merged_edges():
    table = psi_table(rng.normal(0, 1, 50_000), rng.normal(0, 1, 50_000))
    assert len(table) == 10                                         # 10 decile bins, no missing
    assert table["ref_share"].to_numpy() == pytest.approx(0.1, abs=0.001)
    zero_heavy = np.r_[np.zeros(8_000), rng.random(2_000)]          # deciles 1-8 all equal 0
    assert len(psi_table(zero_heavy, zero_heavy)) < 10              # duplicate edges merged


def test_psi_missing_values_get_their_own_bin():
    ref = np.r_[rng.normal(0, 1, 9_000), np.full(1_000, np.nan)]    # 10% missing
    cur = np.r_[rng.normal(0, 1, 7_000), np.full(3_000, np.nan)]    # 30% missing
    table = psi_table(ref, cur).set_index("bin")
    assert table.loc["missing", "ref_share"] == pytest.approx(0.1)
    assert table.loc["missing", "cur_share"] == pytest.approx(0.3)
    assert psi(ref, cur) > 0.1                                      # more missing = a shift


def test_psi_categories_rare_and_unseen_merged_into_other():
    ref = pd.Series(["a"] * 6_000 + ["b"] * 3_980 + ["rare"] * 20)   # "rare" = 0.2% < 0.5%
    cur = pd.Series(["a"] * 5_000 + ["b"] * 4_000 + ["new"] * 1_000)  # "new" never seen
    table = psi_table(ref, cur).set_index("bin")
    assert set(table.index) == {"a", "b", "other"}
    assert table.loc["other", "cur_share"] == pytest.approx(0.1)
    assert psi(ref, ref) == pytest.approx(0.0, abs=1e-12)


def test_psi_empty_bin_stays_finite():
    ref = rng.normal(0, 1, 10_000)
    assert np.isfinite(psi(ref, np.full(10_000, 100.0)))            # all current values in one bin


# ---------------------------------------------------------------- calibration

def test_brier_known_values():
    assert brier([0, 1], [0.0, 1.0]) == pytest.approx(0.0)
    assert brier([0, 1], [0.5, 0.5]) == pytest.approx(0.25)
    assert brier([1, 0, 0, 0], [0.5, 0.0, 0.0, 0.0]) == pytest.approx(0.0625)


def test_brier_skill_baseline_and_perfect():
    y, _ = make_data(default_rate=0.03)
    assert brier_skill(y, np.full(len(y), y.mean())) == pytest.approx(0.0, abs=1e-12)  # baseline
    assert brier_skill(y, y) == pytest.approx(1.0)                                      # perfect
    assert brier_skill(y, np.full(len(y), 0.5)) < 0                                     # worse


def test_brier_skill_baseline_brier_is_rate_times_one_minus_rate():
    y = np.r_[np.ones(31), np.zeros(969)]                             # 3.1% default rate
    rate = y.mean()
    assert brier(y, np.full(len(y), rate)) == pytest.approx(rate * (1 - rate))


def test_pd_band_table_counts_and_calibration():
    pd_ = np.r_[np.full(500, 0.005), np.full(300, 0.03), np.full(200, 0.20)]
    y = np.r_[np.zeros(500), np.r_[np.ones(9), np.zeros(291)], np.r_[np.ones(40), np.zeros(160)]]
    table = pd_band_table(y, pd_).set_index("band")
    assert table["n_cases"].sum() == 1_000
    assert table.loc["0%–1%", "n_cases"] == 500
    assert table.loc["1%–2%", "n_cases"] == 0                       # empty band still listed
    assert table.loc["2%–5%", "observed_rate"] == pytest.approx(0.03)
    assert table.loc["10%+", "mean_pd"] == pytest.approx(0.20)
    assert table.loc["10%+", "difference"] == pytest.approx(0.0)    # perfectly calibrated


def test_pd_band_edges_go_to_the_upper_band():
    table = pd_band_table([0, 0, 0], [0.01, 0.05, 1.0]).set_index("band")
    assert table.loc["1%–2%", "n_cases"] == 1
    assert table.loc["5%–10%", "n_cases"] == 1
    assert table.loc["10%+", "n_cases"] == 1


# ---------------------------------------------------------------- cutoff

def test_profit_curve_hand_calculated():
    # 4 loans of 100, sorted by PD; the riskiest one defaults
    y, pd_, ead = [0, 0, 0, 1], [0.01, 0.02, 0.05, 0.50], [100, 100, 100, 100]
    curve = profit_curve(y, pd_, ead, lgd=0.5, margin=0.1, n_points=5).set_index("approval_rate")
    assert curve.loc[0.0, "realised_profit"] == 0                    # approve nobody
    assert curve.loc[0.75, "realised_profit"] == pytest.approx(30)  # 3 repaid x 10
    assert curve.loc[1.0, "realised_profit"] == pytest.approx(-20)  # 30 - 50 lost on the default
    assert curve.loc[1.0, "expected_loss"] == pytest.approx((0.01 + 0.02 + 0.05 + 0.5) * 0.5 * 100)
    assert curve.loc[0.75, "cutoff_pd"] == pytest.approx(0.05)
    assert curve.loc[1.0, "default_rate"] == pytest.approx(0.25)


def test_profit_curve_peaks_before_approving_everyone():
    y, _ = make_data(n=20_000, default_rate=0.05)
    pd_ = np.clip(0.03 + 0.5 * y + rng.normal(0, 0.05, len(y)), 0.001, 0.999)   # informative PD
    curve = profit_curve(y, pd_, np.full(len(y), 1_000.0), lgd=0.45, margin=0.10)
    best = curve.loc[curve["realised_profit"].idxmax(), "approval_rate"]
    assert 0 < best < 1                                              # neither nobody nor everybody
    assert curve["default_rate"].dropna().is_monotonic_increasing    # riskier as more are approved


def test_psi_sees_a_shift_from_a_constant_reference():
    ref = np.zeros(10_000)
    cur = np.r_[np.zeros(5_000), np.ones(5_000)]
    assert psi(ref, cur) > 1.0                    # half the values left the only reference value
    assert psi(ref, ref) == pytest.approx(0.0, abs=1e-12)