"""Load a saved model version and score cases with it (holdout check in evaluation, the API later)."""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.calibration import PlattCalibrator
from src.train import MODELS_DIR


class ModelVersion:
    def __init__(self, version: str):
        root = MODELS_DIR / version
        self.version = version
        self.features = json.loads((root / "features.json").read_text(encoding="utf-8"))
        self.boosters = [lgb.Booster(model_file=str(p)) for p in sorted(root.glob("fold_*.txt"))]
        self.calibrator = PlattCalibrator.from_dict(json.loads((root / "calibration.json").read_text(encoding="utf-8")))
        self.decision = json.loads((root / "decision.json").read_text(encoding="utf-8"))

    @property
    def feature_names(self) -> list[str]:
        return [f["name"] for f in self.features]

    def check(self, X: pd.DataFrame) -> pd.DataFrame:
        """Schema contract (plan 6.3): missing column -> error, extra columns -> ignored, wrong type -> error."""
        missing = [n for n in self.feature_names if n not in X.columns]
        if missing:
            raise ValueError(f"{len(missing)} features missing, e.g. {missing[:5]}")
        X = X[self.feature_names]
        wrong = [f["name"] for f in self.features
                 if (f["dtype"] == "category") != isinstance(X[f["name"]].dtype, pd.CategoricalDtype)]
        if wrong:
            raise TypeError(f"{len(wrong)} features with the wrong type, e.g. {wrong[:5]}")
        return X

    def score(self, X: pd.DataFrame) -> np.ndarray:
        """Raw score: mean of the fold models' predicted probabilities."""
        X = self.check(X)
        return np.mean([b.predict(X) for b in self.boosters], axis=0)

    def predict_pd(self, X: pd.DataFrame) -> np.ndarray:
        return self.calibrator.predict(self.score(X))

    def band(self, pd_: np.ndarray) -> np.ndarray:
        d = self.decision
        return np.where(pd_ <= d["approve_if_pd_at_most"], "approve",
                        np.where(pd_ <= d["review_if_pd_at_most"], "review", "decline"))