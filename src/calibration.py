"""Probability calibration (model selection).

Platt scaling: PD = 1 / (1 + exp(-(a + b * logit(score)))).
a shifts the overall level, b stretches or squeezes the spread. Monotone, so ranking (Gini) is unchanged.
Fitted by maximum likelihood (log loss). Two parameters: reliable with few defaults, unlike isotonic regression.
"""
import numpy as np
from scipy.optimize import minimize

EPS = 1e-6


def _logit(p) -> np.ndarray:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


class PlattCalibrator:
    def __init__(self, a: float = 0.0, b: float = 1.0):
        self.a, self.b = a, b

    def fit(self, score, y) -> "PlattCalibrator":
        x, y = _logit(score), np.asarray(y, float)

        def loss(theta):                                    # mean log loss
            z = theta[0] + theta[1] * x
            return np.mean(np.logaddexp(0, z) - y * z)

        def grad(theta):
            r = 1 / (1 + np.exp(-(theta[0] + theta[1] * x))) - y
            return np.array([r.mean(), (r * x).mean()])

        result = minimize(loss, x0=[0.0, 1.0], jac=grad, method="BFGS")
        self.a, self.b = (float(v) for v in result.x)
        return self

    def predict(self, score) -> np.ndarray:
        return 1 / (1 + np.exp(-(self.a + self.b * _logit(score))))

    def to_dict(self) -> dict:
        return {"method": "platt", "a": self.a, "b": self.b}

    @classmethod
    def from_dict(cls, d: dict) -> "PlattCalibrator":
        return cls(d["a"], d["b"])