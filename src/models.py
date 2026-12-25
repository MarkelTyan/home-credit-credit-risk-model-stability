"""Model definitions for the experiment runner (src/experiments.py).

Each function takes hyperparameters and returns fit(X_fit, y_fit, X_early, y_early) -> FittedModel.
"""
import warnings

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.compose import ColumnTransformer
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import KBinsDiscretizer, OneHotEncoder

from src.experiments import FittedModel
from src.metrics import RARE_SHARE
from src.validation import SEED

# Expected for columns with few distinct values (booleans, heavy ties): bins merge or a column is constant.
_KBINS_MESSAGES = ["Bins whose width are too small", "Feature .* is constant"]

LGBM_DEFAULTS = {
    "objective": "binary",
    "metric": "auc",
    "learning_rate": 0.05,
    "num_leaves": 63,
    "min_data_in_leaf": 200,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "lambda_l2": 1.0,
    "verbosity": -1,
    "seed": SEED,
}

def lgbm(params: dict | None = None, num_boost_round: int = 5000, early_stopping_rounds: int = 200):
    """LightGBM on all training rows; early stopping on the last weeks of the window (X_early)."""
    p = {**LGBM_DEFAULTS, **(params or {})}

    def fit(X_fit, y_fit, X_early, y_early):
        train = lgb.Dataset(X_fit, y_fit, free_raw_data=True)
        early = lgb.Dataset(X_early, y_early, reference=train)
        booster = lgb.train(
            p, train, num_boost_round=num_boost_round, valid_sets=[early],
            callbacks=[lgb.early_stopping(early_stopping_rounds, verbose=False)],
        )
        booster.free_dataset()          # drop the binned training data: predicting needs only the trees
        best = booster.best_iteration
        return FittedModel(predict=lambda X: booster.predict(X, num_iteration=best),
                           best_iteration=best)

    return fit

def seed_average(make_fit, seeds=(SEED, 1, 2)):
    """Train one model per seed and average their predicted probabilities.

    make_fit(seed) returns a fit function, e.g. lambda s: lgbm({"seed": s}).
    Averaging cancels part of each model's random noise (row and column sampling),
    so comparisons between feature sets are less driven by luck.
    """
    def fit(X_fit, y_fit, X_early, y_early):
        models = [make_fit(s)(X_fit, y_fit, X_early, y_early) for s in seeds]
        iterations = [m.best_iteration for m in models if m.best_iteration is not None]
        return FittedModel(
            predict=lambda X: np.mean([m.predict(X) for m in models], axis=0),
            best_iteration=int(round(np.mean(iterations))) if iterations else None,
        )
    return fit

def _logreg_preprocessor(X: pd.DataFrame, n_bins: int) -> ColumnTransformer:
    categorical = X.select_dtypes("category").columns.tolist()
    numeric = [c for c in X.columns if c not in categorical]
    binned = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("bins", KBinsDiscretizer(n_bins=n_bins, encode="onehot", strategy="quantile",
                                  quantile_method="averaged_inverted_cdf",
                                  subsample=200_000, random_state=SEED, dtype=np.float32)),
    ])
    return ColumnTransformer([
        ("numeric_bins", binned, numeric),
        ("numeric_missing", MissingIndicator(error_on_new=False), numeric),
        ("categorical", OneHotEncoder(handle_unknown="infrequent_if_exist",
                                      min_frequency=RARE_SHARE, dtype=np.float32), categorical),
    ], sparse_threshold=1.0)                                   # keep the result sparse


def logreg(alpha: float = 0.1, n_bins: int = 10, max_rows: int = 300_000, seed: int = SEED):
    """Logistic regression on quantile bins (one-hot) + missing indicators + one-hot categories.

    Trains on fit + early-stopping rows together (no early stopping), sampled down
    to about max_rows rows spread over the whole training window.
    """
    def fit(X_fit, y_fit, X_early, y_early):
        rng = np.random.default_rng(seed)
        share = min(1.0, max_rows / (len(X_fit) + len(X_early)))
        parts = []
        for X_part, y_part in [(X_fit, y_fit), (X_early, y_early)]:
            keep = rng.random(len(X_part)) < share
            parts.append((X_part[keep], y_part[keep]))
        X_train = pd.concat([p[0] for p in parts])
        y_train = np.concatenate([p[1] for p in parts])

        model = make_pipeline(_logreg_preprocessor(X_train, n_bins),
                              LogisticRegression(alpha=alpha, max_iter=2000))
        with warnings.catch_warnings():
            for message in _KBINS_MESSAGES:
                warnings.filterwarnings("ignore", message=message)
            model.fit(X_train, y_train)
        return FittedModel(predict=lambda X: model.predict_proba(X)[:, 1])

    return fit