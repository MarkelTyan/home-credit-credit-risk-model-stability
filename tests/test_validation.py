"""Unit tests for src/validation.py, on synthetic weeks (no database needed)."""
import numpy as np
import pytest

from src.validation import (FORWARD_BLOCKS, development_idx, forward_folds,
                            grouped_folds, holdout_idx)

rng = np.random.default_rng(0)
WEEKS = np.repeat(np.arange(92), 200)                   # weeks 0-91, 200 cases each
TARGET = (rng.random(len(WEEKS)) < 0.05).astype(int)    # ~5% defaults


def weeks_of(idx):
    return set(np.unique(WEEKS[idx]))


def test_holdout_is_weeks_79_to_91():
    assert weeks_of(holdout_idx(WEEKS)) == set(range(79, 92))
    assert weeks_of(development_idx(WEEKS)) == set(range(0, 79))


@pytest.mark.parametrize("make_folds", [
    lambda: forward_folds(WEEKS),
    lambda: grouped_folds(WEEKS, TARGET),
])
def test_no_fold_touches_the_holdout(make_folds):
    holdout = set(holdout_idx(WEEKS))
    for fold in make_folds():
        for idx in (fold.fit_idx, fold.early_stop_idx, fold.valid_idx):
            assert holdout.isdisjoint(idx)


def test_forward_folds_train_strictly_before_validation():
    for fold, (first, last) in zip(forward_folds(WEEKS), FORWARD_BLOCKS):
        assert weeks_of(fold.valid_idx) == set(range(first, last + 1))
        assert weeks_of(fold.train_idx) == set(range(0, first))   # all earlier weeks
        assert WEEKS[fold.train_idx].max() < WEEKS[fold.valid_idx].min()


def test_weeks_39_to_78_validated_exactly_once():
    valid = np.concatenate([f.valid_idx for f in forward_folds(WEEKS)])
    assert len(valid) == len(set(valid))                    # no row twice
    assert weeks_of(valid) == set(range(39, 79))


def test_grouped_folds_keep_weeks_whole_and_cover_every_row_once():
    folds = grouped_folds(WEEKS, TARGET)
    assert len(folds) == 5
    valid = np.concatenate([f.valid_idx for f in folds])
    assert sorted(valid) == sorted(development_idx(WEEKS))  # every dev row exactly once
    for fold in folds:
        assert weeks_of(fold.train_idx).isdisjoint(weeks_of(fold.valid_idx))


@pytest.mark.parametrize("make_folds", [
    lambda: forward_folds(WEEKS),
    lambda: grouped_folds(WEEKS, TARGET),
])
def test_early_stopping_weeks_come_last(make_folds):
    for fold in make_folds():
        es_weeks = weeks_of(fold.early_stop_idx)
        assert len(es_weeks) == 4
        assert min(es_weeks) > WEEKS[fold.fit_idx].max()     # after every fit week
        assert es_weeks.isdisjoint(weeks_of(fold.valid_idx))  # never the scored weeks