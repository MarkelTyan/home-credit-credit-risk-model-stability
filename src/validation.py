"""Train / validation / holdout splits 

Three samples, all defined by week number (week_num 0-91):

1. Final holdout: weeks 79-91. Never used for any decision; the chosen
   pipeline is scored on it once, in Phase 6.
2. Forward-chaining folds on development weeks 0-78: train on all weeks up to
   a point, validate on the next 10-week block. Used for every decision
   (features, hyperparameters, model choice).
3. Grouped folds (StratifiedGroupKFold, whole weeks, stratified on target) on
   weeks 0-78. Used to train the final models and get out-of-fold predictions;
   their scores are optimistic and never reported as performance.

In every fold, the last 4 weeks of the training window are held back for early
stopping, so early stopping never sees the rows being scored.

All functions return row POSITIONS (0, 1, 2, ...) into the arrays passed in,
so they work with numpy arrays and with DataFrames via df.iloc[positions].
"""
from dataclasses import dataclass

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

HOLDOUT_FIRST_WEEK = 79
HOLDOUT_LAST_WEEK = 91
FORWARD_BLOCKS = [(39, 48), (49, 58), (59, 68), (69, 78)]  # validation weeks, inclusive
EARLY_STOPPING_WEEKS = 4
N_GROUPED_FOLDS = 5
SEED = 42


@dataclass(frozen=True)
class Fold:
    """Row positions for one fold."""
    name: str
    fit_idx: np.ndarray         # rows the model is trained on
    early_stop_idx: np.ndarray  # last weeks of the training window, for early stopping
    valid_idx: np.ndarray       # rows that are scored

    @property
    def train_idx(self) -> np.ndarray:
        """The whole training window (fit + early stopping rows)."""
        return np.sort(np.concatenate([self.fit_idx, self.early_stop_idx]))


def is_holdout(weeks) -> np.ndarray:
    """True for rows in the final holdout (weeks 79-91)."""
    weeks = np.asarray(weeks)
    return (weeks >= HOLDOUT_FIRST_WEEK) & (weeks <= HOLDOUT_LAST_WEEK)


def holdout_idx(weeks) -> np.ndarray:
    """Positions of the holdout rows."""
    return np.flatnonzero(is_holdout(weeks))


def development_idx(weeks) -> np.ndarray:
    """Positions of the development rows (weeks 0-78)."""
    return np.flatnonzero(np.asarray(weeks) < HOLDOUT_FIRST_WEEK)


def inner_split(train_idx, weeks, n_weeks: int = EARLY_STOPPING_WEEKS):
    """Split a training window into (fit rows, early-stopping rows).

    The early-stopping rows are the last n_weeks distinct weeks of the window.
    """
    train_idx = np.asarray(train_idx)
    train_weeks = np.asarray(weeks)[train_idx]
    last_weeks = np.unique(train_weeks)[-n_weeks:]
    in_last = np.isin(train_weeks, last_weeks)
    return train_idx[~in_last], train_idx[in_last]


def forward_folds(weeks) -> list[Fold]:
    """Expanding-window folds: train 0-38 -> validate 39-48, ..., train 0-68 -> validate 69-78."""
    weeks = np.asarray(weeks)
    folds = []
    for first, last in FORWARD_BLOCKS:
        train_idx = np.flatnonzero(weeks < first)
        valid_idx = np.flatnonzero((weeks >= first) & (weeks <= last))
        fit_idx, early_stop_idx = inner_split(train_idx, weeks)
        folds.append(Fold(f"forward_{first}_{last}", fit_idx, early_stop_idx, valid_idx))
    return folds


def grouped_folds(weeks, target, n_splits: int = N_GROUPED_FOLDS, seed: int = SEED) -> list[Fold]:
    """StratifiedGroupKFold on the development weeks: whole weeks per fold, similar default rates.

    The training window of a grouped fold is not one block of time, so its
    "last 4 weeks" are the 4 highest week numbers it contains.
    """
    weeks, target = np.asarray(weeks), np.asarray(target)
    dev = development_idx(weeks)
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds = []
    for k, (train_pos, valid_pos) in enumerate(
            splitter.split(np.zeros(len(dev)), target[dev], groups=weeks[dev])):
        fit_idx, early_stop_idx = inner_split(dev[train_pos], weeks)
        folds.append(Fold(f"grouped_{k}", fit_idx, early_stop_idx, dev[valid_pos]))
    return folds