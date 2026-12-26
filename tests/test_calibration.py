import numpy as np

from src.calibration import PlattCalibrator, _logit


def _data(a=-1.0, b=0.8, n=200_000, seed=0):
    rng = np.random.default_rng(seed)
    score = rng.uniform(0.005, 0.3, n)
    true_pd = 1 / (1 + np.exp(-(a + b * _logit(score))))
    return score, rng.binomial(1, true_pd)


def test_recovers_known_parameters():
    score, y = _data()
    cal = PlattCalibrator().fit(score, y)
    assert abs(cal.a - (-1.0)) < 0.1 and abs(cal.b - 0.8) < 0.05


def test_mean_pd_matches_default_rate_on_fit_data():
    score, y = _data()
    cal = PlattCalibrator().fit(score, y)
    assert abs(cal.predict(score).mean() - y.mean()) < 1e-4       # property of the fitted intercept


def test_order_is_unchanged():
    score, y = _data()
    pd_ = PlattCalibrator().fit(score, y).predict(score)
    assert (np.argsort(score, kind="stable") == np.argsort(pd_, kind="stable")).all()