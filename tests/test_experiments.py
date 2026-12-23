import numpy as np
import pandas as pd
import pytest

from src.experiments import FittedModel, run_forward_cv
from src.metrics import gini


@pytest.fixture(scope="module")
def run():
    rng = np.random.default_rng(0)
    weeks = np.repeat(np.arange(79), 300)                  # development weeks only
    y = rng.binomial(1, 0.3, len(weeks))                   # >= 50 defaults in every week
    X = pd.DataFrame({"signal": y + rng.normal(0, 1, len(y)), "week": weeks})
    ids = pd.DataFrame({"case_id": np.arange(len(y)), "week_num": weeks, "target": y})

    seen = []
    def fit(X_fit, y_fit, X_early, y_early):
        seen.append({"fit_max": X_fit["week"].max(), "early_min": X_early["week"].min(),
                     "early_max": X_early["week"].max()})
        return FittedModel(predict=lambda X: X["signal"].to_numpy())

    return run_forward_cv(fit, X, ids, verbose=False), pd.DataFrame(seen)


def test_models_never_see_the_scored_weeks(run):
    result, seen = run
    first_scored = result.predictions.groupby("fold")["week_num"].min().to_numpy()
    assert (seen["fit_max"] < seen["early_min"]).all()          # early stopping = last weeks of the window
    assert (seen["early_max"] == first_scored - 1).all()        # ... and right before the scored block


def test_each_validation_case_scored_once(run):
    result, _ = run
    p = result.predictions
    assert p["case_id"].is_unique
    assert p["week_num"].min() == 39 and p["week_num"].max() == 78
    assert len(result.weekly) == 40 and result.weekly["fold"].notna().all()


def test_fold_scores_match_metrics(run):
    result, _ = run
    for fold, p in result.predictions.groupby("fold"):
        expected = gini(p["target"], p["score"])
        assert result.folds.set_index("fold").loc[fold, "gini"] == pytest.approx(expected)
    assert result.summary["gini_mean"] == pytest.approx(result.folds["gini"].mean())