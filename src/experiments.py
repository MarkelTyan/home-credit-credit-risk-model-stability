"""Run a model on the forward-chaining folds, score it, and save the results.

Every experiment goes through run_forward_cv, so all results are
computed the same way:
- the folds come from src/validation.py (train on all earlier weeks, score the next block);
- the model gets the training window as fit rows + early-stopping rows (last 4 weeks);
- scores are Gini / KS / PR-AUC per fold, plus weekly Gini over weeks 39-78
  (each week scored by the one fold that predicted it) and its trend.

A model is a function fit(X_fit, y_fit, X_early, y_early) -> FittedModel.
"""
import json
import time
from dataclasses import dataclass
from typing import Callable
import ctypes
import gc
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

import re
import pyarrow as pa

from src.db import get_engine, read_sql
from src.metrics import gini, gini_trend, ks, pr_auc, weekly_gini
from src.validation import forward_folds, HOLDOUT_FIRST_WEEK


@dataclass
class FittedModel:
    predict: Callable[[pd.DataFrame], np.ndarray]   # risk scores, higher = riskier
    best_iteration: int | None = None               # tree models with early stopping


@dataclass
class CVResult:
    predictions: pd.DataFrame   # case_id, week_num, fold, target, score (validation rows)
    folds: pd.DataFrame         # one row per fold: sizes, gini, ks, pr_auc, best_iteration, seconds
    weekly: pd.DataFrame        # one row per validation week: week_num, fold, n_cases, n_defaults, gini, used
    summary: dict               # means over folds + weekly Gini trend
    models: list | None = None  # one per fold, when run with keep_models=True


@dataclass
class FittedModel:
    predict: Callable[[pd.DataFrame], np.ndarray]   # risk scores, higher = riskier
    best_iteration: int | None = None               # tree models with early stopping
    model: object = None                            # the trained model itself, when it must be saved


def _release_memory() -> None:
    """Free unreachable objects and hand freed heap memory back to the OS (Linux)."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:                    # not Linux: nothing to trim
        pass


GROUP_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def load_features(groups: list[str], first_holdout_week: int = HOLDOUT_FIRST_WEEK) -> pd.DataFrame:
    """Development cases with case_id, week_num, target and the columns of features.agg_<group>.
    Rows are ordered by case_id, so the same data always gives the same model.
    """
    bad = [g for g in groups if not GROUP_NAME.match(g)]
    if bad:
        raise ValueError(f"Unexpected group names: {bad}")
    joins = "\n".join(f"LEFT JOIN features.agg_{g} USING (case_id)" for g in groups)
    query = (
        "SELECT *\n"
        "FROM (SELECT case_id, week_num, target FROM raw.base WHERE week_num < :first_holdout_week) AS b\n"
        f"{joins}\n"
        "ORDER BY case_id"
    )
    return read_sql(query, {"first_holdout_week": first_holdout_week})


def load_case_features(first_holdout_week: int = HOLDOUT_FIRST_WEEK) -> pd.DataFrame:
    """Development cases with case_id, week_num, target and every column of features.case_features.
    Rows are ordered by case_id, so the same data always gives the same model.
    """
    return read_sql(
        "SELECT *\n"
        "FROM (SELECT case_id, week_num, target FROM raw.base WHERE week_num < :first_holdout_week) AS b\n"
        "JOIN features.case_features USING (case_id)\n"
        "ORDER BY case_id",
        {"first_holdout_week": first_holdout_week})


FEATURE_LIST = Path(__file__).resolve().parents[1] / "docs/feature_list.json"


def load_feature_list(path: Path = FEATURE_LIST) -> list[str]:
    """The model's features, in order, from the schema contract (docs/feature_list.json)."""
    return [f["name"] for f in json.loads(Path(path).read_text(encoding="utf-8"))["features"]]


def model_frame(df: pd.DataFrame, id_columns=("case_id", "week_num", "target")):
    """Split into (X, ids): numbers and flags -> float32, text -> category.

    Feature tables hold no dates (the cleaning views turn them into days), so a date
    column here means a cleaning view missed it: fail rather than guess.
    """
    ids = df[list(id_columns)].reset_index(drop=True)
    columns = {}
    for c in df.columns:
        if c in id_columns:
            continue
        kind = df[c].dtype.pyarrow_dtype
        if pa.types.is_date(kind) or pa.types.is_timestamp(kind):
            raise TypeError(f"{c} is still a date: it should be days before the decision")
        if pa.types.is_string(kind) or pa.types.is_large_string(kind):
            columns[c] = pd.Categorical(df[c].to_numpy(dtype=object, na_value=None))
        else:
            columns[c] = df[c].to_numpy(dtype=np.float32, na_value=np.nan)
    return pd.DataFrame(columns), ids


def run_forward_cv(fit, X: pd.DataFrame, ids: pd.DataFrame, verbose: bool = True,
                   folds=None, keep_models: bool = False) -> CVResult:
    """Train `fit` on each fold and score its validation rows (default: the forward-chaining folds).

    folds: a list of Fold objects (e.g. grouped_folds(...)); None = forward_folds(weeks).
    keep_models: also return the trained model of each fold (FittedModel.model), e.g. to save them.
    """
    weeks = ids["week_num"].to_numpy(dtype=int)
    y = ids["target"].to_numpy(dtype=int)
    case_ids = ids["case_id"].to_numpy()
    folds = forward_folds(weeks) if folds is None else folds

    predictions, fold_rows, models = [], [], []
    for fold in folds:
        started = time.time()
        model = fit(X.iloc[fold.fit_idx], y[fold.fit_idx],
                    X.iloc[fold.early_stop_idx], y[fold.early_stop_idx])
        seconds = time.time() - started
        models.append(model.model)

        score = np.asarray(model.predict(X.iloc[fold.valid_idx]), dtype=float)
        y_valid = y[fold.valid_idx]
        fold_rows.append({
            "fold": fold.name, "n_valid": len(y_valid), "n_defaults": int(y_valid.sum()),
            "gini": gini(y_valid, score), "ks": ks(y_valid, score), "pr_auc": pr_auc(y_valid, score),
            "best_iteration": model.best_iteration, "train_seconds": seconds,
        })
        predictions.append(pd.DataFrame({
            "case_id": case_ids[fold.valid_idx], "week_num": weeks[fold.valid_idx],
            "fold": fold.name, "target": y_valid, "score": score,
        }))
        if verbose:
            r = fold_rows[-1]
            print(f"{fold.name}: gini {r['gini']:.4f}  ks {r['ks']:.4f}  "
                  f"best_iteration {r['best_iteration']}  {seconds:.0f}s", flush=True)

    predictions = pd.concat(predictions, ignore_index=True)
    folds_table = pd.DataFrame(fold_rows)
    folds_table["best_iteration"] = folds_table["best_iteration"].astype("Int32")

    weekly = weekly_gini(predictions["target"], predictions["score"], predictions["week_num"])
    trend = gini_trend(weekly)                               # uses metrics' column name "week"
    weekly = weekly.rename(columns={"week": "week_num"})     # database column name
    week_fold = predictions.groupby("week_num")["fold"].first()
    weekly.insert(1, "fold", weekly["week_num"].map(week_fold))

    summary = {
        "gini_mean": float(folds_table["gini"].mean()),
        "ks_mean": float(folds_table["ks"].mean()),
        "weekly_gini_mean": trend["mean"],
        "weekly_gini_slope": trend["slope"],
        "weekly_gini_residual_std": trend["residual_std"],
    }
    if verbose:
        print({k: round(v, 4) for k, v in summary.items()})
    return CVResult(predictions, folds_table, weekly, summary, models if keep_models else None)


def save_run(result: CVResult, *, run_id: str, phase: int, feature_set: str, model: str,
             params: dict, n_features: int, notes: str | None = None) -> None:
    """Write a run to the results schema, replacing any earlier run with the same run_id.

    Everything happens in one transaction: either the whole run is saved or nothing is.
    """
    run = {"run_id": run_id, "phase": phase, "feature_set": feature_set, "model": model,
           "params": json.dumps(params, default=str), "n_features": int(n_features),
           "notes": notes, **result.summary}
    with get_engine().begin() as conn:
        # ON DELETE CASCADE removes the old run's folds, weeks and predictions too
        conn.execute(text("DELETE FROM results.experiment_runs WHERE run_id = :run_id"),
                     {"run_id": run_id})
        conn.execute(text("""
            INSERT INTO results.experiment_runs
                (run_id, phase, feature_set, model, params, n_features, notes,
                 gini_mean, ks_mean, weekly_gini_mean, weekly_gini_slope, weekly_gini_residual_std)
            VALUES
                (:run_id, :phase, :feature_set, :model, CAST(:params AS jsonb), :n_features, :notes,
                 :gini_mean, :ks_mean, :weekly_gini_mean, :weekly_gini_slope, :weekly_gini_residual_std)
        """), run)
        for frame, table in [(result.folds, "cv_fold_metrics"),
                             (result.weekly, "cv_weekly_gini"),
                             (result.predictions[["case_id", "fold", "score"]], "cv_predictions")]:
            frame.assign(run_id=run_id).to_sql(table, conn, schema="results", if_exists="append",
                                               index=False, chunksize=50_000)