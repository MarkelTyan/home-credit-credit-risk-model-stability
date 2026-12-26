"""Weight of Evidence (WoE) encoding for the logistic regression scorecard.

Fitted on training rows only. Per feature:
- numbers: quantile bins from the training data, plus a bin for missing values;
- categories: frequent values (at least RARE_SHARE of rows) kept, rare and unseen values -> "other",
  missing -> its own bin.
WoE of a bin = ln(share of defaulters in the bin / share of non-defaulters in the bin): positive = riskier.
IV of a feature = sum over bins of (share of defaulters - share of non-defaulters) * WoE.
"""
import numpy as np
import pandas as pd

from src.metrics import RARE_SHARE

MISSING, OTHER = "__missing__", "__other__"


class WoEEncoder:
    def __init__(self, n_bins: int = 10, rare_share: float = RARE_SHARE, smoothing: float = 0.5):
        self.n_bins, self.rare_share, self.smoothing = n_bins, rare_share, smoothing

    def _keys(self, column: str, s: pd.Series) -> pd.Series:
        """Bin label of every row: an integer bin for numbers, a value / OTHER / MISSING for categories."""
        if column in self.categories_:
            frequent = self.categories_[column]
            keys = s.astype(object).where(s.isin(frequent), OTHER)
            return keys.where(s.notna(), MISSING)
        v = s.to_numpy(dtype=float)
        bins = np.searchsorted(self.edges_[column], v, side="right")
        return pd.Series(np.where(np.isnan(v), -1, bins), index=s.index)      # -1 = missing

    def fit(self, X: pd.DataFrame, y) -> "WoEEncoder":
        y = np.asarray(y)
        n_bad, n_good = y.sum(), len(y) - y.sum()
        self.edges_, self.categories_, self.woe_, self.iv_ = {}, {}, {}, {}
        for c in X.columns:
            s = X[c]
            if isinstance(s.dtype, pd.CategoricalDtype):
                shares = s.value_counts(normalize=True)
                self.categories_[c] = set(shares.index[shares >= self.rare_share])
            else:
                v = s.to_numpy(dtype=float)
                inner = np.linspace(0, 1, self.n_bins + 1)[1:-1]
                self.edges_[c] = np.unique(np.nanquantile(v, inner)) if np.isfinite(v).any() else np.array([])
            keys = self._keys(c, s)
            counts = pd.crosstab(keys, y)
            bad = counts.get(1, 0) + self.smoothing
            good = counts.get(0, 0) + self.smoothing
            k = len(counts)
            bad_share = bad / (n_bad + self.smoothing * k)
            good_share = good / (n_good + self.smoothing * k)
            woe = np.log(bad_share / good_share)
            self.woe_[c] = woe.to_dict()
            self.iv_[c] = float(((bad_share - good_share) * woe).sum())
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """WoE value of every cell; bins never seen in training -> 0 (average risk)."""
        out = {}
        for c in X.columns:
            keys = self._keys(c, X[c])
            woe = self.woe_[c]
            if c in self.categories_ and OTHER not in woe:
                woe = {**woe, OTHER: 0.0}
            out[c] = keys.map(woe).fillna(0.0).astype(np.float32)
        return pd.DataFrame(out, index=X.index)