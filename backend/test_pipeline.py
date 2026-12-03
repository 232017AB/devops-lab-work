"""Direct local inference check against backend/models/model_bundle.joblib."""

import json
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
bundle = joblib.load(ROOT / "backend/models/model_bundle.joblib")
with (ROOT / "backend/test_payload.json").open(encoding="utf-8") as f:
    payload = json.load(f)

raw_features = bundle["raw_features"]
model_features = bundle["features"]
assert set(raw_features) == set(payload), "Payload keys must match raw_features"

frame = pd.DataFrame([[payload[f] for f in raw_features]], columns=raw_features)
frame["G1_G2"] = frame["G1"] * frame["G2"]
frame = frame[model_features]

model = bundle["pipeline"]
labels = bundle["class_labels"]
pred_idx = int(model.predict(frame)[0])
print("Prediction class index:", pred_idx, "->", labels[pred_idx])
if hasattr(model, "predict_proba"):
    print("Probabilities:", model.predict_proba(frame).tolist())
print("PASS: local inference")
