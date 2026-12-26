"""Model definitions for the experiment runner (src/experiments.py).

Each function takes hyperparameters and returns fit(X_fit, y_fit, X_early, y_early) -> FittedModel.
early_stopping_rounds=None: train exactly num_boost_round trees (the early-stopping rows are then not used).
"""
import warnings

import numpy as np
import pandas as pd
import lightgbm as lgb
import xgboost as xgb
from sklearn.compose import ColumnTransformer
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import KBinsDiscretizer, OneHotEncoder

from src.experiments import FittedModel
from src.metrics import RARE_SHARE
from src.validation import SEED
from src.woe import WoEEncoder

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
        if early_stopping_rounds is None:                       # a fixed number of trees
            booster = lgb.train(p, train, num_boost_round=num_boost_round)
            best = num_boost_round
        else:
            early = lgb.Dataset(X_early, y_early, reference=train)
            booster = lgb.train(p, train, num_boost_round=num_boost_round, valid_sets=[early],
                                callbacks=[lgb.early_stopping(early_stopping_rounds, verbose=False)])
            best = booster.best_iteration
        return FittedModel(predict=lambda X: booster.predict(X, num_iteration=best), best_iteration=best, model=booster)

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


def logreg(C: float = 0.1, n_bins: int = 10, max_rows: int = 300_000, seed: int = SEED):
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
                              LogisticRegression(alpha=1.0/C, max_iter=2000))
        with warnings.catch_warnings():
            for message in _KBINS_MESSAGES:
                warnings.filterwarnings("ignore", message=message)
            model.fit(X_train, y_train)
        return FittedModel(predict=lambda X: model.predict_proba(X)[:, 1])

    return fit

XGB_DEFAULTS = {
    "objective": "binary:logistic",
    "eval_metric": "auc",
    "eta": 0.05,               # learning rate, as LightGBM
    "max_depth": 6,            # about as complex as LightGBM's 63 leaves
    "min_child_weight": 5,     # minimum sum of hessians in a leaf (~ 170 cases at a 3% default rate)
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "lambda": 1.0,
    "tree_method": "hist",     # histogram method: fast, the same idea as LightGBM's bins
    "max_bin": 255,
    "seed": SEED,
}


def xgboost(params: dict | None = None, num_boost_round: int = 5000, early_stopping_rounds: int = 200):
    """XGBoost on all training rows; early stopping on the last weeks of the window (X_early).
    Categories are handled natively (enable_categorical)."""
    p = {**XGB_DEFAULTS, **(params or {})}

    def fit(X_fit, y_fit, X_early, y_early):
        train = xgb.QuantileDMatrix(X_fit, y_fit, enable_categorical=True, max_bin=p["max_bin"])
        early = xgb.QuantileDMatrix(X_early, y_early, ref=train, enable_categorical=True, max_bin=p["max_bin"])
        booster = xgb.train(p, train, num_boost_round=num_boost_round, evals=[(early, "early")],
                            early_stopping_rounds=early_stopping_rounds, verbose_eval=False)
        best = booster.best_iteration + 1                        # number of trees to use
        return FittedModel(
            predict=lambda X: booster.predict(xgb.DMatrix(X, enable_categorical=True),
                                              iteration_range=(0, best)),
            best_iteration=best,
        )

    return fit


def woe_scorecard(max_features: int = 40, min_iv: float = 0.02, max_corr: float = 0.6, n_bins: int = 10,
                  C: float = 1.0, max_rows: int = 300_000, seed: int = SEED):
    """WoE logistic regression scorecard, everything fitted on the training window:
    1. WoE bins for every feature; candidates = IV at least min_iv;
    2. go down the IV ranking, keep a feature only if its WoE correlates below max_corr with every feature
       already kept (so the scorecard covers different kinds of information), at most max_features;
    3. logistic regression; while a coefficient is not positive, remove the most negative one and refit.
    Trains on fit + early-stopping rows (no early stopping), sampled to about max_rows."""
    def fit(X_fit, y_fit, X_early, y_early):
        rng = np.random.default_rng(seed)
        share = min(1.0, max_rows / (len(X_fit) + len(X_early)))
        parts = [(Xp[keep], yp[keep]) for Xp, yp in [(X_fit, y_fit), (X_early, y_early)]
                 for keep in [rng.random(len(Xp)) < share]]
        X_train = pd.concat([p[0] for p in parts])
        y_train = np.concatenate([p[1] for p in parts])

        encoder = WoEEncoder(n_bins=n_bins).fit(X_train, y_train)
        iv = pd.Series(encoder.iv_).sort_values(ascending=False)
        candidates = iv.index[iv >= min_iv].tolist()
        W = encoder.transform(X_train[candidates])
        corr = W.corr().abs()

        chosen = []
        for c in candidates:                                   # strongest first
            if len(chosen) == max_features:
                break
            if not chosen or corr.loc[c, chosen].max() < max_corr:
                chosen.append(c)

        while True:                                            # remove sign flips one at a time
            model = LogisticRegression(alpha=1.0 / C, max_iter=1000).fit(W[chosen], y_train)
            coefs = pd.Series(model.coef_[0], index=chosen)
            if (coefs > 0).all() or len(chosen) == 1:
                break
            chosen.remove(coefs.idxmin())

        return FittedModel(predict=lambda X: model.predict_proba(encoder.transform(X[chosen]))[:, 1])

    return fit