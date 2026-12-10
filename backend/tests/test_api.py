"""Automated tests for the stage-wise conformal Flask prediction API."""

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import FEATURES, REQUIRED_FEATURES, app  # noqa: E402
from ml_core import calibrate_lac, conformal_quantile, prediction_sets  # noqa: E402

PAYLOAD = json.loads((ROOT / "backend/test_payload.json").read_text(encoding="utf-8"))
client = app.test_client()


def post(payload):
    return client.post("/predict", json=payload)


# ------------------------------------------------------------------ basic endpoints
def test_health():
    body = client.get("/health").get_json()
    assert body["status"] == "ok"
    assert body["features"] == len(FEATURES)
    assert body["stages"] == 3


def test_lab_hello_endpoint():
    body = client.get("/api/hello").get_json()
    assert body == {"message": "Hello from Flask Backend!", "status": "success"}


def test_cors_header_for_angular_origin():
    response = client.get("/api/hello", headers={"Origin": "http://localhost:4200"})
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:4200"


def test_stages_endpoint():
    stages = client.get("/stages").get_json()["stages"]
    assert [s["stage"] for s in stages] == [0, 1, 2]
    assert "G1" not in stages[0]["raw_features"]
    assert "G2" in stages[2]["raw_features"]


# ------------------------------------------------------------------ stage selection
def test_predict_stage2_full_payload():
    response = post(PAYLOAD)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["stage"] == 2
    assert len(body["probabilities"]) == 5
    assert abs(sum(body["probabilities"]) - 1) < 1e-3
    assert body["set_size"] == len(body["prediction_set"]) >= 1
    assert body["risk_level"] in {"high", "possible", "low"}
    assert isinstance(body["refer_to_advisor"], bool)


def test_predict_stage1_without_g2():
    payload = {k: v for k, v in PAYLOAD.items() if k != "G2"}
    body = post(payload).get_json()
    assert body["stage"] == 1


def test_predict_stage0_without_grades():
    payload = {k: v for k, v in PAYLOAD.items() if k not in ("G1", "G2")}
    body = post(payload).get_json()
    assert body["stage"] == 0


def test_null_grades_mean_stage0():
    payload = dict(PAYLOAD, G1=None, G2=None)
    assert post(payload).get_json()["stage"] == 0


def test_g2_without_g1_rejected():
    payload = {k: v for k, v in PAYLOAD.items() if k != "G1"}
    assert post(payload).status_code == 400


def test_failing_student_is_referred():
    failing = dict(PAYLOAD, failures=3, G1=3, G2=2, absences=20)
    body = post(failing).get_json()
    assert body["refer_to_advisor"] is True
    assert body["class_index"] in (0, 1)


def test_referral_consistent_with_set():
    body = post(PAYLOAD).get_json()
    at_risk_in_set = any(i in (0, 1) for i in body["prediction_set_indices"])
    assert body["refer_to_advisor"] == at_risk_in_set


# ------------------------------------------------------------------ validation
def test_predict_missing_required_feature():
    incomplete = dict(PAYLOAD)
    incomplete.pop(REQUIRED_FEATURES[0])
    assert post(incomplete).status_code == 400


def test_predict_extra_feature():
    assert post(dict(PAYLOAD, hacker=1)).status_code == 400


def test_predict_invalid_json():
    response = client.post("/predict", data="not-json", content_type="application/json")
    assert response.status_code == 400


def test_predict_out_of_range():
    assert post(dict(PAYLOAD, G1=99)).status_code == 400


def test_predict_bad_reason():
    assert post(dict(PAYLOAD, reason="money")).status_code == 400


# ------------------------------------------------------------------ conformal maths
def test_conformal_quantile_finite_sample():
    scores = np.linspace(0, 1, 9)  # n = 9, alpha = 0.1 -> ceil(10*0.9)/9 = 1 -> max
    assert conformal_quantile(scores, 0.1) == 1.0


def test_prediction_sets_never_empty_and_cover_calibration():
    rng = np.random.default_rng(0)
    proba = rng.dirichlet(np.ones(5), size=400)
    y = np.array([rng.choice(5, p=p) for p in proba])
    calib = calibrate_lac(proba[:200], y[:200], alpha=0.1)
    for mode in ("marginal", "mondrian", "riskgroup"):
        sets = prediction_sets(proba[200:], calib, mode)
        assert sets.any(axis=1).all()
        coverage = sets[np.arange(200), y[200:]].mean()
        assert coverage >= 0.8  # 0.9 target, slack for sampling noise
