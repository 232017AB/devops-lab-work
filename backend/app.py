"""Flask REST API: stage-wise conformal early warning for at-risk students.

Endpoints
  GET  /            welcome message
  GET  /api/hello   Lab 13 connectivity check
  GET  /health      service + model status
  GET  /stages      the three early-warning stages and their required features
  POST /predict     grade prediction + conformal prediction set + advisor referral

The stage is selected automatically from the grades supplied:
  no G1/G2 -> Stage 0, G1 only -> Stage 1, G1 and G2 -> Stage 2.
"""

from __future__ import annotations

import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS

from ml_core import AT_RISK_CLASSES, add_engineered, prediction_sets

BASE = Path(__file__).resolve().parent
BUNDLE = joblib.load(BASE / "models" / "model_bundle.joblib")
STAGES = BUNDLE["stages"]
CLASS_LABELS = BUNDLE["class_labels"]
ALPHA = BUNDLE["conformal_alpha"]
MODE = BUNDLE["conformal_mode"]
MODEL_NAME = BUNDLE["model_name"]
TASK = BUNDLE.get("task", "classification")

NUMERIC_RANGES = {
    "Medu": (0, 4),
    "Fedu": (0, 4),
    "studytime": (1, 4),
    "failures": (0, 3),
    "Dalc": (1, 5),
    "Walc": (1, 5),
    "absences": (0, 75),
    "G1": (0, 20),
    "G2": (0, 20),
}
ALLOWED_REASONS = {"course", "home", "reputation", "other"}
REQUIRED_FEATURES = STAGES[0]["raw_features"]
OPTIONAL_FEATURES = ["G1", "G2"]
FEATURES = REQUIRED_FEATURES + OPTIONAL_FEATURES

CORS_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CORS_ORIGINS", "http://localhost:4200,http://127.0.0.1:4200"
    ).split(",")
    if o.strip()
]

app = Flask(__name__)
CORS(app, origins=CORS_ORIGINS)


def bad_request(error: str, **extra):
    return jsonify(error=error, **extra), 400


@app.get("/")
def home():
    return jsonify(message="Welcome to the Student Early-Warning Flask Backend!")


@app.get("/api/hello")
def hello():
    return jsonify(message="Hello from Flask Backend!", status="success")


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        features=len(FEATURES),
        task=TASK,
        model=MODEL_NAME,
        stages=len(STAGES),
        conformal={"alpha": ALPHA, "mode": MODE},
    )


@app.get("/stages")
def stages():
    return jsonify(
        stages=[
            {"stage": k, "name": v["name"], "raw_features": v["raw_features"]}
            for k, v in sorted(STAGES.items())
        ]
    )


def validate(data: dict):
    """Return (cleaned_dict, stage) or (Response, None) on validation failure."""
    missing = [f for f in REQUIRED_FEATURES if f not in data]
    extra = [f for f in data if f not in FEATURES]
    if missing or extra:
        return bad_request("Input schema mismatch", missing=missing, extra=extra), None

    cleaned = {}
    for field in FEATURES:
        val = data.get(field)
        if field in OPTIONAL_FEATURES and val is None:
            continue
        if field == "reason":
            if not isinstance(val, str) or val not in ALLOWED_REASONS:
                return bad_request(
                    "Invalid input", detail=f"reason must be one of {sorted(ALLOWED_REASONS)}"
                ), None
            cleaned[field] = val
            continue
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return bad_request("Invalid input", detail=f"{field} must be a number"), None
        low, high = NUMERIC_RANGES[field]
        if not low <= val <= high:
            return bad_request(
                "Invalid input", detail=f"{field} must be between {low} and {high}"
            ), None
        cleaned[field] = float(val)

    has_g1, has_g2 = "G1" in cleaned, "G2" in cleaned
    if has_g2 and not has_g1:
        return bad_request("Invalid input", detail="G2 requires G1"), None
    stage = 2 if has_g2 else 1 if has_g1 else 0
    return cleaned, stage


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return bad_request("Expected a JSON object")

    cleaned, stage = validate(data)
    if stage is None:
        return cleaned

    spec = STAGES[stage]
    frame = pd.DataFrame([{f: cleaned[f] for f in spec["raw_features"]}])
    frame = add_engineered(frame)[spec["model_features"]]

    try:
        proba = spec["pipeline"].predict_proba(frame)
        sets = prediction_sets(proba, spec["calibration"], MODE)[0]
    except (ValueError, TypeError) as exc:
        return bad_request("Invalid input", detail=str(exc))
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify(error="Prediction processing failed"), 500

    pred_idx = int(np.argmax(proba[0]))
    set_idx = [int(i) for i in np.flatnonzero(sets)]
    refer = any(i in AT_RISK_CLASSES for i in set_idx)
    if pred_idx in AT_RISK_CLASSES:
        risk_level = "high"
    elif refer:
        risk_level = "possible"
    else:
        risk_level = "low"

    return jsonify(
        prediction=CLASS_LABELS[pred_idx],
        class_index=pred_idx,
        class_labels=CLASS_LABELS,
        probabilities=[round(float(p), 4) for p in proba[0]],
        stage=stage,
        stage_name=spec["name"],
        prediction_set=[CLASS_LABELS[i] for i in set_idx],
        prediction_set_indices=set_idx,
        set_size=len(set_idx),
        coverage_target=round(1 - ALPHA, 2),
        conformal_mode=MODE,
        refer_to_advisor=refer,
        risk_level=risk_level,
        task=TASK,
        model=MODEL_NAME,
        disclaimer="Research/teaching prototype only. Not an official academic evaluation.",
    )


if __name__ == "__main__":
    app.run(
        host=os.environ.get("FLASK_HOST", "127.0.0.1"),
        port=int(os.environ.get("FLASK_PORT", "5000")),
        debug=False,
    )
