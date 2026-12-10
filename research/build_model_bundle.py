"""Train the deployable stage-wise conformal Hybrid ensemble and save the API bundle.

For each stage (0, 1, 2): fit preprocessing + SMOTE + Hybrid (0.7 XGBoost + 0.3 DNN) on
the 60% training split, calibrate the conformal thresholds on the 20% calibration split,
and report a sanity check on the 20% test split. Writes backend/models/model_bundle.joblib.

Run:  .venv/Scripts/python.exe research/build_model_bundle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
from imblearn.over_sampling import SMOTE
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research"))

from ml_core import (  # noqa: E402
    CLASS_LABELS,
    STAGES,
    build_preprocessor,
    calibrate_lac,
    prediction_sets,
)
from novelty_experiments import load_real_data, make_models  # noqa: E402

SEED = 42
ALPHA = 0.10
MODE = "riskgroup"
OUT = ROOT / "backend" / "models" / "model_bundle.joblib"


def main() -> None:
    df = load_real_data()
    y = df["target"].to_numpy()
    idx = np.arange(len(df))
    idx_tr, idx_tmp = train_test_split(idx, test_size=0.4, stratify=y, random_state=SEED)
    idx_cal, idx_te = train_test_split(idx_tmp, test_size=0.5, stratify=y[idx_tmp], random_state=SEED)

    stages = {}
    for stage, spec in STAGES.items():
        feats = spec["model"]
        X = df[feats]
        pre = build_preprocessor(feats).fit(X.iloc[idx_tr])
        X_bal, y_bal = SMOTE(random_state=SEED).fit_resample(pre.transform(X.iloc[idx_tr]), y[idx_tr])
        hybrid = make_models(SEED)["Hybrid"].fit(X_bal, y_bal)
        pipe = Pipeline([("preprocessor", pre), ("classifier", hybrid)])

        calib = calibrate_lac(pipe.predict_proba(X.iloc[idx_cal]), y[idx_cal], ALPHA)
        te_p = pipe.predict_proba(X.iloc[idx_te])
        sets = prediction_sets(te_p, calib, MODE)
        y_te = y[idx_te]
        pred = te_p.argmax(axis=1)
        print(
            f"Stage {stage}: acc={accuracy_score(y_te, pred):.3f} "
            f"macroF1={f1_score(y_te, pred, average='macro'):.3f} "
            f"coverage={sets[np.arange(len(y_te)), y_te].mean():.3f} "
            f"avg_set={sets.sum(1).mean():.2f}"
        )
        stages[stage] = {
            "name": spec["name"],
            "raw_features": spec["raw"],
            "model_features": feats,
            "pipeline": pipe,
            "calibration": calib,
        }

    bundle = {
        "bundle_format": 2,
        "model_name": "Hybrid soft voting (0.7 XGBoost + 0.3 DNN) + conformal",
        "model_version": "2.0",
        "task": "classification",
        "class_labels": CLASS_LABELS,
        "conformal_alpha": ALPHA,
        "conformal_mode": MODE,
        "stages": stages,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, OUT, compress=3)
    print(f"Saved {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
