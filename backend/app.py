"""Flask REST API serving the packaged XGBoost student performance model."""

from pathlib import Path

import joblib
import pandas as pd
from flask import Flask, jsonify, request

BASE = Path(__file__).resolve().parent
BUNDLE = joblib.load(BASE / "models/model_bundle.joblib")
MODEL = BUNDLE["pipeline"]
FEATURES = BUNDLE["raw_features"]
MODEL_FEATURES = BUNDLE["features"]
CLASS_LABELS = BUNDLE["class_labels"]
TASK = BUNDLE.get("task", "classification")
MODEL_NAME = BUNDLE.get("model_name", "XGBoost")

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

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        features=len(FEATURES),
        task=TASK,
        model=MODEL_NAME,
    )


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object"), 400

    missing = [f for f in FEATURES if f not in data]
    extra = [f for f in data if f not in FEATURES]
    if missing or extra:
        return (
            jsonify(error="Input schema mismatch", missing=missing, extra=extra),
            400,
        )

    cleaned = {}
    for field in FEATURES:
        val = data[field]
        if field == "reason":
            if not isinstance(val, str) or val not in ALLOWED_REASONS:
                return (
                    jsonify(
                        error="Invalid input",
                        detail=f"reason must be one of {sorted(ALLOWED_REASONS)}",
                    ),
                    400,
                )
            cleaned[field] = val
        else:
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                return (
                    jsonify(
                        error="Invalid input",
                        detail=f"{field} must be a number",
                    ),
                    400,
                )
            low, high = NUMERIC_RANGES[field]
            if val < low or val > high:
                return (
                    jsonify(
                        error="Invalid input",
                        detail=f"{field} must be between {low} and {high}",
                    ),
                    400,
                )
            cleaned[field] = float(val)

    frame = pd.DataFrame([[cleaned[f] for f in FEATURES]], columns=FEATURES)
    frame["G1_G2"] = frame["G1"] * frame["G2"]
    frame = frame[MODEL_FEATURES]

    try:
        pred_idx = int(MODEL.predict(frame)[0])
        pred_label = CLASS_LABELS[pred_idx]
        result = {
            "prediction": pred_label,
            "class_index": pred_idx,
            "class_labels": CLASS_LABELS,
            "task": TASK,
            "model": MODEL_NAME,
            "disclaimer": "Research/teaching prototype only. Not an official academic evaluation.",
        }
        if TASK == "classification" and hasattr(MODEL, "predict_proba"):
            result["probabilities"] = [
                round(float(p), 4) for p in MODEL.predict_proba(frame)[0].tolist()
            ]
        return jsonify(result)
    except (ValueError, TypeError) as exc:
        return jsonify(error="Invalid input", detail=str(exc)), 400
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify(error="Prediction processing failed"), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
