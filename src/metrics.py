"""Evaluation metrics. Every experiment is scored with these
functions, so all results are comparable.

Convention: a higher score means a higher risk of default (target = 1).

Part 1: Gini, KS, weekly Gini, Gini trend, Gini drop.
Part 2: PR-AUC, PSI/CSI, Brier score, PD-band table, profit curve.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve

MIN_WEEKLY_DEFAULTS = 50  # weeks with fewer defaults are too noisy for trend statistics


def _check_two_classes(y_true) -> np.ndarray:
    y_true = np.asarray(y_true)
    if np.unique(y_true).size < 2:
        raise ValueError("Gini and KS need both defaulters and non-defaulters.")
    return y_true


def gini(y_true, score) -> float:
    """Gini = 2 * ROC-AUC - 1. 1 = perfect ranking, 0 = random, -1 = perfectly inverted."""
    y_true = _check_two_classes(y_true)
    return float(2 * roc_auc_score(y_true, score) - 1)


def ks(y_true, score) -> float:
    """Kolmogorov-Smirnov: largest gap between the cumulative score distributions
    of defaulters and non-defaulters (= max of TPR - FPR). Between 0 and 1."""
    y_true = _check_two_classes(y_true)
    fpr, tpr, _ = roc_curve(y_true, score)
    return float(np.max(tpr - fpr))


def weekly_gini(y_true, score, weeks, min_defaults: int = MIN_WEEKLY_DEFAULTS) -> pd.DataFrame:
    """Gini per week, with a flag for the weeks used in trend statistics.

    Returns one row per week: week, n_cases, n_defaults, gini, used.
    A week is used only if it has at least min_defaults defaults and at least
    one non-default. Gini is NaN for weeks with only one class.
    """
    data = pd.DataFrame({"y": np.asarray(y_true), "score": np.asarray(score),
                         "week": np.asarray(weeks)})
    rows = []
    for week, group in data.groupby("week", sort=True):
        n_cases, n_defaults = len(group), int(group["y"].sum())
        both_classes = 0 < n_defaults < n_cases
        rows.append({
            "week": week,
            "n_cases": n_cases,
            "n_defaults": n_defaults,
            "gini": gini(group["y"], group["score"]) if both_classes else np.nan,
            "used": both_classes and n_defaults >= min_defaults,
        })
    return pd.DataFrame(rows)


def gini_trend(weekly: pd.DataFrame) -> dict:
    """Mean, slope and residual std of weekly Gini (used weeks only).

    slope: change in Gini per week of a straight line fitted through the weekly
    values (negative = performance falling over time).
    residual_std: how much the weeks scatter around that line (lower = steadier).
    """
    used = weekly[weekly["used"]]
    if len(used) < 3:
        raise ValueError(f"Need at least 3 usable weeks for a trend, got {len(used)}.")
    x, y = used["week"].to_numpy(float), used["gini"].to_numpy(float)
    slope, intercept = np.polyfit(x, y, deg=1)
    residuals = y - (intercept + slope * x)
    return {
        "n_weeks": len(used),
        "mean": float(y.mean()),
        "slope": float(slope),
        "intercept": float(intercept),
        "residual_std": float(residuals.std()),
    }


def gini_drop(reference_gini: float, comparison_gini: float) -> float:
    """Relative fall in Gini: (reference - comparison) / reference.

    E.g. reference = grouped-CV OOF Gini, comparison = forward-chaining Gini.
    0.10 means a 10% relative drop; negative means the comparison is better.
    """
    return float((reference_gini - comparison_gini) / reference_gini)