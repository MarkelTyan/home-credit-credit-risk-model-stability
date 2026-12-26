"""Save a trained model version to models/<version>/.

A version folder holds everything needed to score with the model and to know how it was made:
the fold models, the feature list (schema contract), the parameters and metadata (package versions,
git commit, training weeks, metrics). Versions are never overwritten.
"""
import json
import subprocess
from datetime import datetime, timezone
from importlib.metadata import version as package_version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT / "models"
PACKAGES = ["lightgbm", "numpy", "pandas", "pyarrow", "scikit-learn"]


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:                       # git not installed in the container, or not a repository
        return "unknown"


def save_model_version(version: str, boosters: list, features: list[dict], params: dict, metadata: dict) -> Path:
    out = MODELS_DIR / version
    if out.exists():
        raise FileExistsError(f"{out} already exists: model versions are never overwritten")
    out.mkdir(parents=True)
    for k, booster in enumerate(boosters):
        booster.save_model(str(out / f"fold_{k}.txt"), num_iteration=booster.best_iteration)
    (out / "features.json").write_text(json.dumps(features, indent=2), encoding="utf-8")
    (out / "params.json").write_text(json.dumps(params, indent=2, default=str), encoding="utf-8")
    meta = {
        "version": version,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_uncommitted_changes": _git("status", "--porcelain") not in ("", "unknown"),
        "packages": {p: package_version(p) for p in PACKAGES},
        **metadata,
    }
    (out / "metadata.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    return out


def add_to_version(version: str, filename: str, content: dict) -> Path:
    """Add a file to an existing version (e.g. calibration, decision policy). Existing files are never replaced."""
    path = MODELS_DIR / version / filename
    if not path.parent.exists():
        raise FileNotFoundError(f"model version {version} does not exist")
    if path.exists():
        raise FileExistsError(f"{path} already exists: files in a version are never overwritten")
    path.write_text(json.dumps(content, indent=2, default=str), encoding="utf-8")
    return path