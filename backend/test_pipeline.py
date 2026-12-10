"""Direct local inference check against backend/models/model_bundle.joblib (all stages)."""

import json
import sys
from pathlib import Path

import joblib
import pandas as pd

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))

from ml_core import add_engineered, prediction_sets  # noqa: E402

bundle = joblib.load(BACKEND / "models/model_bundle.joblib")
payload = json.loads((BACKEND / "test_payload.json").read_text(encoding="utf-8"))
labels = bundle["class_labels"]

for stage, spec in sorted(bundle["stages"].items()):
    frame = pd.DataFrame([{f: payload[f] for f in spec["raw_features"]}])
    frame = add_engineered(frame)[spec["model_features"]]
    proba = spec["pipeline"].predict_proba(frame)
    pset = prediction_sets(proba, spec["calibration"], bundle["conformal_mode"])[0]
    print(
        f"{spec['name']}: top-1 = {labels[int(proba.argmax())]}, "
        f"set = {[labels[i] for i in pset.nonzero()[0]]}"
    )
print("PASS: local inference")
