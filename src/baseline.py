"""Preparation of the depth-0 data for the baseline.

Rules that prevent leakage are applied (docs/data_quality.md,
"Timing and leakage"). Data-quality fixes are left to model optimization, where their gain
is measured against this baseline.
Depth 0 has no planned dates: firstdatedue_489d is 99.3% before the decision, so it is an event date.
"""
import re

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc

ID_COLUMNS = ["case_id", "week_num", "date_decision", "target"]   # never features

# When the data was obtained, not when something happened: never a feature.
RETRIEVAL_DATE = re.compile(r"^(responsedate|assignmentdate|recorddate|refreshdate|lastupdate)_")
# Mostly dated after the decision: dropped.
POST_DECISION_COLUMNS = {"lastrepayingdate_696d", "validfrom_1069d"}


def days_before(dates: pd.Series, decision: pd.Series) -> np.ndarray:
    """date_decision - date in days, as float32 (NaN where missing).

    Positive = before the decision, negative = after it.
    """
    days = pc.days_between(pa.array(dates.array), pa.array(decision.array))
    return pc.cast(days, pa.float32()).to_numpy(zero_copy_only=False)


def prepare_depth0(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Apply the timing rules and convert the columns to model-ready types.

    df: the frame from sql/baseline/01_depth0.sql (Arrow-backed dtypes).

    Returns (X, ids, report):
      X       features: float32 for numbers, booleans and dates (days before the
              decision); pandas category for text
      ids     case_id, week_num, target: for splitting and scoring only
      report  what each rule did, to show in the notebook
    """
    ids = df[["case_id", "week_num", "target"]].reset_index(drop=True)
    candidates = [c for c in df.columns if c not in ID_COLUMNS]
    retrieval = [c for c in candidates if RETRIEVAL_DATE.match(c)]
    post_decision = [c for c in candidates if c in POST_DECISION_COLUMNS]
    removed = set(retrieval) | set(post_decision)

    columns, date_rows = {}, []
    for c in candidates:
        if c in removed:
            continue
        kind = df[c].dtype.pyarrow_dtype
        if pa.types.is_date(kind):
            days = days_before(df[c], df["date_decision"])
            after = days < 0                                  # NaN compares as False
            date_rows.append({"column": c,
                              "values": int((~np.isnan(days)).sum()),
                              "after_decision": int(after.sum())})
            days[after] = np.nan                              # events after the decision -> NULL
            columns[c] = days
        elif pa.types.is_string(kind) or pa.types.is_large_string(kind):
            columns[c] = pd.Categorical(df[c].to_numpy(dtype=object, na_value=None))
        else:                                                 # numbers and booleans
            columns[c] = df[c].to_numpy(dtype=np.float32, na_value=np.nan)

    dates = pd.DataFrame(date_rows)
    if len(dates):
        dates["share_after"] = dates["after_decision"] / dates["values"].where(dates["values"] > 0)
    report = {"retrieval_dates_dropped": retrieval,
              "post_decision_columns_dropped": post_decision,
              "dates": dates}
    return pd.DataFrame(columns), ids, report