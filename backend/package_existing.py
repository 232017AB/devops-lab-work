"""Package the trained XGBoost pipeline into backend/models/model_bundle.joblib."""

import pickle
import shutil
from pathlib import Path

import joblib

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
MODELS_DIR = BACKEND_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

for filename in ("xgboost_model.pkl", "knn_model.pkl"):
    src = ROOT_DIR / filename
    dst = MODELS_DIR / filename
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)

SOURCE = MODELS_DIR / "xgboost_model.pkl"
RAW_FEATURES = [
    "Medu",
    "Fedu",
    "reason",
    "studytime",
    "failures",
    "Dalc",
    "Walc",
    "absences",
    "G1",
    "G2",
]
MODEL_FEATURES = RAW_FEATURES + ["G1_G2"]
CLASS_LABELS = [
    "F (At-Risk)",
    "D (At-Risk)",
    "C (Average)",
    "B (Good)",
    "A (Excellent)",
]

with SOURCE.open("rb") as f:
    pipeline = pickle.load(f)

assert hasattr(pipeline, "predict"), "Artifact must implement predict"

bundle = {
    "pipeline": pipeline,
    "raw_features": RAW_FEATURES,
    "features": MODEL_FEATURES,
    "class_labels": CLASS_LABELS,
    "task": "classification",
    "model_name": "XGBoost",
    "model_version": "1.0",
}

out_path = MODELS_DIR / "model_bundle.joblib"
joblib.dump(bundle, out_path)
print(f"Saved model bundle to {out_path} ({len(RAW_FEATURES)} raw -> {len(MODEL_FEATURES)} model features)")
