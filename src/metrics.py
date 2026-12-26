"""Evaluation metrics. Every experiment is scored with these
functions, so all results are comparable.

Convention: a higher score means a higher risk of default (target = 1).
A PD (probability of default) is a calibrated score between 0 and 1.

Ranking (step 1 of model selection):   gini, ks, pr_auc
Stability (step 2):                    weekly_gini, gini_trend, gini_drop, psi_table, psi
Calibration (step 3):                  brier, brier_skill, pd_band_table
Cutoff (step 4):                       profit_curve
"""
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

MIN_WEEKLY_DEFAULTS = 50   # weeks with fewer defaults are too noisy for trend statistics
PSI_EPSILON = 1e-4         # stands in for an empty bin's share, so the logarithm stays finite
RARE_SHARE = 0.005         # categories below 0.5% of the reference are merged into "other"
DEFAULT_PD_BANDS = [0.0, 0.01, 0.02, 0.05, 0.10, np.inf]
MISSING = "missing"
OTHER = "other"


# ---------------------------------------------------------------- ranking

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


def pr_auc(y_true, score) -> float:
    """Area under the precision-recall curve (average precision). Supplementary only.

    Random ranking scores about the default rate, perfect ranking scores 1.
    Unlike Gini it depends on the default rate, so it can't be compared across periods
    with different default rates.
    """
    y_true = _check_two_classes(y_true)
    return float(average_precision_score(y_true, score))


# ---------------------------------------------------------------- stability over time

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

    0.10 means a 10% relative drop; negative means the comparison is better.
    """
    return float((reference_gini - comparison_gini) / reference_gini)


# ---------------------------------------------------------------- population stability

def _numeric_bins(reference: pd.Series, current: pd.Series, n_bins: int):
    """Bins for numeric values: one bin per value when the reference has at most n_bins distinct values
    (plus "other" for values never seen in the reference), otherwise deciles (n_bins) of the reference
    with duplicate edges merged and open-ended first and last bins. Missing values in their own bin.
    Returns the bin labels of reference and current, and the bins in their natural order."""
    distinct = np.unique(reference.dropna().to_numpy(float))
    if len(distinct) <= n_bins:          # few values (constants, flags, small counts): one bin per value
        names = [f"= {v:.4g}" for v in distinct]

        def label_values(values: pd.Series) -> pd.Series:
            x = values.to_numpy(float)
            out = np.full(len(x), OTHER, dtype=object)          # values never seen in the reference
            if len(distinct):
                idx = np.minimum(np.searchsorted(distinct, x), len(distinct) - 1)
                match = distinct[idx] == x
                out[match] = np.array(names, dtype=object)[idx[match]]
            out[np.isnan(x)] = MISSING
            return pd.Series(out, index=values.index)

        return label_values(reference), label_values(current), names + [OTHER, MISSING]

    # many values: reference deciles (this part runs only when the branch above did not return)
    edges = np.unique(np.nanquantile(reference.to_numpy(float), np.linspace(0, 1, n_bins + 1)))
    inner = edges[1:-1]                          # first and last bin are open-ended
    bounds = np.r_[-np.inf, inner, np.inf]
    names = [f"({lo:.4g}, {hi:.4g}]" for lo, hi in zip(bounds[:-1], bounds[1:])]

    def label(values: pd.Series) -> pd.Series:
        x = values.to_numpy(float)
        idx = np.searchsorted(inner, x, side="left")      # value on an edge -> lower bin
        out = np.array(names, dtype=object)[np.minimum(idx, len(names) - 1)]
        out[np.isnan(x)] = MISSING
        return pd.Series(out, index=values.index)

    return label(reference), label(current), names + [MISSING]


def _category_bins(reference: pd.Series, current: pd.Series, rare_share: float):
    """Bins for categories: one bin per category, categories below rare_share of the
    reference (and categories never seen in the reference) merged into "other",
    missing values in their own bin.
    Returns the bin labels of reference and current, and the bins in a fixed order."""
    ref_shares = reference.dropna().value_counts(normalize=True)
    keep = list(ref_shares[ref_shares >= rare_share].index)   # most common first

    def label(values: pd.Series) -> pd.Series:
        out = values.astype(object).where(values.isin(keep), OTHER)
        return out.where(values.notna(), MISSING)

    return label(reference), label(current), keep + [OTHER, MISSING]


def psi_table(reference, current, n_bins: int = 10, rare_share: float = RARE_SHARE,
              eps: float = PSI_EPSILON) -> pd.DataFrame:
    """Population Stability Index, bin by bin, of current values against reference values.

    Works for a model score (PSI) and for a feature (then usually called CSI).
    Numeric values: bins are the reference's deciles (duplicate edges merged).
    Other values: one bin per category (rare ones merged into "other").
    Missing values always get their own bin, so a change in missingness counts as a shift.
    An empty bin's share is replaced by eps so the logarithm stays finite.

    Returns one row per bin: bin, ref_share, cur_share, psi (that bin's contribution).
    """
    reference, current = pd.Series(reference), pd.Series(current)
    if pd.api.types.is_numeric_dtype(reference) and not pd.api.types.is_bool_dtype(reference):
        ref_bins, cur_bins, order = _numeric_bins(reference, current, n_bins)
    else:
        ref_bins, cur_bins, order = _category_bins(reference, current, rare_share)

    table = pd.DataFrame({"ref_share": ref_bins.value_counts(normalize=True).reindex(order),
                          "cur_share": cur_bins.value_counts(normalize=True).reindex(order)}).fillna(0.0)
    table = table[(table["ref_share"] > 0) | (table["cur_share"] > 0)]   # drop bins empty in both
    ref = table["ref_share"].clip(lower=eps)
    cur = table["cur_share"].clip(lower=eps)
    table["psi"] = (cur - ref) * np.log(cur / ref)
    return table.rename_axis("bin").reset_index()


def psi(reference, current, n_bins: int = 10, rare_share: float = RARE_SHARE,
        eps: float = PSI_EPSILON) -> float:
    """Population Stability Index of current against reference (sum of psi_table).

    Rule of thumb: < 0.1 stable, 0.1-0.25 moderate shift, > 0.25 significant shift.
    """
    return float(psi_table(reference, current, n_bins, rare_share, eps)["psi"].sum())


# ---------------------------------------------------------------- calibration

def brier(y_true, pd_) -> float:
    """Brier score: mean of (PD - outcome)^2. 0 = perfect; lower is better."""
    y_true, pd_ = np.asarray(y_true, float), np.asarray(pd_, float)
    return float(np.mean((pd_ - y_true) ** 2))


def brier_skill(y_true, pd_, reference_rate: float | None = None) -> float:
    """Brier skill score: 1 - Brier / Brier of a constant prediction.

    The constant is the sample's own default rate unless reference_rate is given.
    1 = perfect, 0 = no better than predicting the average rate, < 0 = worse than that.
    """
    y_true = np.asarray(y_true, float)
    rate = y_true.mean() if reference_rate is None else reference_rate
    baseline = brier(y_true, np.full_like(y_true, rate))
    return float(1 - brier(y_true, pd_) / baseline)


def pd_band_table(y_true, pd_, bands=DEFAULT_PD_BANDS) -> pd.DataFrame:
    """Predicted versus observed default rate per PD band (calibration check).

    bands are the band edges; each band includes its lower edge, not its upper one.
    Returns one row per band: band, n_cases, share, n_defaults, mean_pd, observed_rate,
    difference (observed - predicted).
    """
    data = pd.DataFrame({"y": np.asarray(y_true, float), "pd": np.asarray(pd_, float)})
    labels = [f"{lo:.0%}–{hi:.0%}" if np.isfinite(hi) else f"{lo:.0%}+"
              for lo, hi in zip(bands[:-1], bands[1:])]
    data["band"] = pd.cut(data["pd"], bins=bands, labels=labels, right=False)
    table = (data.groupby("band", observed=False)
                 .agg(n_cases=("y", "size"), n_defaults=("y", "sum"),
                      mean_pd=("pd", "mean"), observed_rate=("y", "mean"))
                 .reset_index())
    table["share"] = table["n_cases"] / len(data)
    table["difference"] = table["observed_rate"] - table["mean_pd"]
    return table[["band", "n_cases", "share", "n_defaults", "mean_pd", "observed_rate", "difference"]]


# ---------------------------------------------------------------- cutoff

def profit_curve(y_true, pd_, ead, lgd: float = 0.45, margin: float = 0.10,
                 n_points: int = 101) -> pd.DataFrame:
    """Profit and expected loss against approval rate, approving the lowest PDs first.

    Simplified economics (assumptions, stated in the write-up):
      repaid loan:    + margin * EAD   (interest margin earned over the loan's life)
      defaulted loan: - lgd * EAD      (share of the exposure lost)
    realised_profit uses the actual outcomes; expected_profit and expected_loss use the PDs
    (EL = PD * LGD * EAD). Returns one row per approval rate in a grid of n_points from 0 to 1:
    approval_rate, n_approved, cutoff_pd (highest PD approved), default_rate,
    expected_loss, expected_profit, realised_profit.
    """
    y_true, pd_, ead = (np.asarray(a, float) for a in (y_true, pd_, ead))
    order = np.argsort(pd_, kind="stable")
    y, p, e = y_true[order], pd_[order], ead[order]

    # running totals over applicants sorted from lowest to highest PD
    zero = np.zeros(1)
    cum_defaults = np.concatenate([zero, np.cumsum(y)])
    cum_el = np.concatenate([zero, np.cumsum(p * lgd * e)])
    cum_expected = np.concatenate([zero, np.cumsum((1 - p) * margin * e - p * lgd * e)])
    cum_realised = np.concatenate([zero, np.cumsum((1 - y) * margin * e - y * lgd * e)])

    rates = np.linspace(0, 1, n_points)
    k = np.round(rates * len(y)).astype(int)     # number approved at each approval rate
    with np.errstate(invalid="ignore", divide="ignore"):
        default_rate = np.where(k > 0, cum_defaults[k] / k, np.nan)
    cutoff = np.where(k > 0, p[np.maximum(k - 1, 0)], np.nan)
    return pd.DataFrame({"approval_rate": rates, "n_approved": k, "cutoff_pd": cutoff,
                         "default_rate": default_rate, "expected_loss": cum_el[k],
                         "expected_profit": cum_expected[k], "realised_profit": cum_realised[k]})