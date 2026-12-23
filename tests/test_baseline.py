from datetime import date

import numpy as np
import pandas as pd
import pyarrow as pa
import pytest

from src.baseline import prepare_depth0


def arrow(values, type_):
    return pd.Series(pd.arrays.ArrowExtensionArray(pa.array(values, type=type_)))


@pytest.fixture(scope="module")
def prepared():
    decision = date(2020, 1, 10)
    df = pd.DataFrame({
        "case_id": arrow([1, 2, 3], pa.int64()),
        "week_num": arrow([0, 0, 1], pa.int16()),
        "date_decision": arrow([decision] * 3, pa.date32()),
        "target": arrow([0, 1, 0], pa.int8()),
        "lastdelinqdate_224d": arrow([date(2020, 1, 1), date(2020, 1, 20), None], pa.date32()),
        "firstdatedue_489d": arrow([date(2020, 2, 9), None, None], pa.date32()),
        "responsedate_1012d": arrow([date(2020, 1, 15)] * 3, pa.date32()),
        "validfrom_1069d": arrow([None] * 3, pa.date32()),
        "amount_1a": arrow([1.5, None, 3.0], pa.float64()),
        "flag_1l": arrow([True, None, False], pa.bool_()),
        "type_1m": arrow(["a", None, "b"], pa.string()),
    })
    return prepare_depth0(df)


def test_removed_columns(prepared):
    X, ids, report = prepared
    assert report["retrieval_dates_dropped"] == ["responsedate_1012d"]
    assert report["post_decision_columns_dropped"] == ["validfrom_1069d"]
    assert set(X.columns) == {"lastdelinqdate_224d", "firstdatedue_489d", "amount_1a", "flag_1l", "type_1m"}
    assert list(ids.columns) == ["case_id", "week_num", "target"]


def test_event_after_decision_is_null(prepared):
    X, _, _ = prepared
    np.testing.assert_array_equal(X["lastdelinqdate_224d"], [9, np.nan, np.nan])


def test_firstdatedue_is_an_event_date(prepared):
    X, _, _ = prepared
    np.testing.assert_array_equal(X["firstdatedue_489d"], [np.nan, np.nan, np.nan])


def test_model_ready_types(prepared):
    X, _, _ = prepared
    assert X["amount_1a"].dtype == np.float32 and X["flag_1l"].dtype == np.float32
    np.testing.assert_array_equal(X["flag_1l"], [1, np.nan, 0])
    assert isinstance(X["type_1m"].dtype, pd.CategoricalDtype)
    assert X["type_1m"].isna().tolist() == [False, True, False]