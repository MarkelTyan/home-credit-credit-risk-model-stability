import numpy as np
import pandas as pd

from src.woe import WoEEncoder


def _data():
    rng = np.random.default_rng(0)
    x = rng.uniform(0, 1, 20_000)
    y = rng.binomial(1, 0.02 + 0.2 * x)                               # risk rises with x
    x[:1_000] = np.nan                                                 # some missing values
    cat = pd.Categorical(rng.choice(["a", "b", "c"], 20_000, p=[0.6, 0.398, 0.002]))
    return pd.DataFrame({"x": x, "cat": cat}), y


def test_woe_rises_with_risk_and_missing_has_its_own_bin():
    X, y = _data()
    enc = WoEEncoder(n_bins=5).fit(X, y)
    numeric_bins = sorted(k for k in enc.woe_["x"] if k >= 0)
    woes = [enc.woe_["x"][k] for k in numeric_bins]
    assert all(a < b for a, b in zip(woes, woes[1:]))                 # monotone, as built
    assert -1 in enc.woe_["x"]                                         # missing bin
    assert enc.iv_["x"] > 0.1


def test_rare_and_unseen_categories_go_to_other():
    X, y = _data()
    enc = WoEEncoder().fit(X, y)
    assert "c" not in enc.categories_["cat"]                           # 0.2% < 0.5%: rare
    new = pd.DataFrame({"x": [0.5], "cat": pd.Categorical(["zzz"])})
    w = enc.transform(new)
    assert np.isfinite(w.loc[0, "cat"])                                # unseen value gets a WoE, no error


def test_iv_is_never_negative():
    X, y = _data()
    enc = WoEEncoder().fit(X, y)
    assert all(v >= 0 for v in enc.iv_.values())