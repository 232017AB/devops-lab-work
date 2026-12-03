"""Automated positive and negative tests for the Flask prediction API."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import FEATURES, app  # noqa: E402

PAYLOAD = json.loads((ROOT / "backend/test_payload.json").read_text(encoding="utf-8"))


def test_health():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["features"] == len(FEATURES)


def test_predict_valid():
    response = app.test_client().post("/predict", json=PAYLOAD)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert "prediction" in body
    assert "probabilities" in body
    assert len(body["probabilities"]) == 5


def test_predict_missing_feature():
    incomplete = dict(PAYLOAD)
    incomplete.pop(FEATURES[0])
    response = app.test_client().post("/predict", json=incomplete)
    assert response.status_code == 400


def test_predict_invalid_json():
    response = app.test_client().post(
        "/predict", data="not-json", content_type="application/json"
    )
    assert response.status_code == 400


def test_predict_out_of_range():
    bad = dict(PAYLOAD)
    bad["G1"] = 99
    response = app.test_client().post("/predict", json=bad)
    assert response.status_code == 400
