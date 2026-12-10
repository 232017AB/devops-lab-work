"""Shared ML core: stage definitions, preprocessing, hybrid ensemble, conformal prediction.

Novelty implemented on top of Wan et al. (2026):

A. Stage-wise early warning
   Stage 0 (semester start): background/behavioural features only (no grades)
   Stage 1 (after first period): + G1
   Stage 2 (after second period): + G1, G2 and the G1_G2 interaction (base-paper setting)

B. Conformal prediction for at-risk referral
   A split-conformal layer wraps the XGBoost + DNN soft-voting ensemble and outputs a
   *prediction set* of grades with a target coverage of 1 - alpha. Class-conditional
   (Mondrian) thresholds give the coverage guarantee per grade, including the minority
   at-risk grades F and D. A student is referred to an advisor whenever the set contains
   F or D, which turns model uncertainty into an explicit, auditable decision rule.

This module is imported by both `research/novelty_experiments.py` and `backend/app.py`,
so it must stay free of heavy optional dependencies.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder, StandardScaler

GRADE_SHORT = ["F", "D", "C", "B", "A"]
CLASS_LABELS = [
    "F (At-Risk)",
    "D (At-Risk)",
    "C (Average)",
    "B (Good)",
    "A (Excellent)",
]
AT_RISK_CLASSES = (0, 1)

# Ten features selected by ANOVA F-test in the base paper (Dataset 1).
BACKGROUND_FEATURES = [
    "Medu",
    "Fedu",
    "reason",
    "studytime",
    "failures",
    "Dalc",
    "Walc",
    "absences",
]

STAGES: dict[int, dict] = {
    0: {
        "name": "Stage 0 - Semester start",
        "raw": BACKGROUND_FEATURES,
        "model": BACKGROUND_FEATURES,
    },
    1: {
        "name": "Stage 1 - After first-period grade (G1)",
        "raw": BACKGROUND_FEATURES + ["G1"],
        "model": BACKGROUND_FEATURES + ["G1"],
    },
    2: {
        "name": "Stage 2 - After second-period grade (G2)",
        "raw": BACKGROUND_FEATURES + ["G1", "G2"],
        "model": BACKGROUND_FEATURES + ["G1", "G2", "G1_G2"],
    },
}

CATEGORICAL = ["reason"]


def discretize_g3(series: pd.Series) -> pd.Series:
    """Map G3 (0-20) to 0=F (0-7), 1=D (8-9), 2=C (10-12), 3=B (13-15), 4=A (16-20)."""
    return pd.cut(series, bins=[-1, 7, 9, 12, 15, 20], labels=[0, 1, 2, 3, 4]).astype(int)


def add_engineered(frame: pd.DataFrame) -> pd.DataFrame:
    """Add the G1_G2 'academic momentum' interaction term when both grades exist."""
    frame = frame.copy()
    if "G1" in frame.columns and "G2" in frame.columns:
        frame["G1_G2"] = frame["G1"] * frame["G2"]
    return frame


def build_preprocessor(model_features: list[str]) -> ColumnTransformer:
    cat_cols = [c for c in CATEGORICAL if c in model_features]
    num_cols = [c for c in model_features if c not in cat_cols]
    return ColumnTransformer(
        transformers=[
            (
                "cat",
                Pipeline(
                    [
                        (
                            "encoder",
                            OrdinalEncoder(
                                handle_unknown="use_encoded_value", unknown_value=-1
                            ),
                        ),
                        ("scaler", StandardScaler()),
                    ]
                ),
                cat_cols,
            ),
            ("num", StandardScaler(), num_cols),
        ]
    )


class SoftVotingHybrid(BaseEstimator, ClassifierMixin):
    """Weighted soft voting over already-configured probabilistic classifiers.

    Mirrors the base paper's XGBoost (0.7) + DNN (0.3) ensemble.
    """

    def __init__(self, estimators: list[tuple[str, object]], weights: list[float]):
        self.estimators = estimators
        self.weights = weights

    def fit(self, X, y):
        self.fitted_ = [(name, clone(est).fit(X, y)) for name, est in self.estimators]
        self.classes_ = np.unique(y)
        return self

    def predict_proba(self, X):
        w = np.asarray(self.weights, dtype=float)
        w = w / w.sum()
        probs = [est.predict_proba(X) for _, est in self.fitted_]
        return np.tensordot(w, np.stack(probs), axes=1)

    def predict(self, X):
        return self.classes_[np.argmax(self.predict_proba(X), axis=1)]


# --------------------------------------------------------------------------- conformal
def conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    """Finite-sample corrected (1 - alpha) quantile used by split conformal prediction."""
    n = len(scores)
    if n == 0:
        return 1.0
    level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
    return float(np.quantile(scores, level, method="higher"))


def calibrate_lac(
    cal_proba: np.ndarray, y_cal: np.ndarray, alpha: float, n_classes: int = 5
) -> dict:
    """Fit marginal and class-conditional (Mondrian) LAC thresholds.

    Non-conformity score s(x, y) = 1 - p_hat(y | x).
    """
    y_cal = np.asarray(y_cal)
    scores = 1.0 - cal_proba[np.arange(len(y_cal)), y_cal]
    marginal = conformal_quantile(scores, alpha)
    per_class = [conformal_quantile(scores[y_cal == k], alpha) for k in range(n_classes)]
    # Risk-group conditional: pool F+D (at-risk) and C+B+A (not at-risk) so each group has
    # enough calibration points; guarantees coverage >= 1 - alpha for at-risk students.
    at_risk = np.isin(y_cal, AT_RISK_CLASSES)
    q_risk = conformal_quantile(scores[at_risk], alpha)
    q_safe = conformal_quantile(scores[~at_risk], alpha)
    group_qhat = [q_risk if k in AT_RISK_CLASSES else q_safe for k in range(n_classes)]
    return {
        "alpha": alpha,
        "marginal_qhat": marginal,
        "class_qhat": per_class,
        "group_qhat": group_qhat,
        "n_calibration": int(len(y_cal)),
    }


def prediction_sets(proba: np.ndarray, calib: dict, mode: str = "riskgroup") -> np.ndarray:
    """Boolean matrix [n_samples, n_classes]; True means grade is inside the set.

    mode: "marginal" (one threshold), "mondrian" (one per grade) or
    "riskgroup" (one for F/D, one for C/B/A - the proposed default).
    """
    scores = 1.0 - proba
    if mode == "marginal":
        sets = scores <= calib["marginal_qhat"]
    elif mode == "mondrian":
        sets = scores <= np.asarray(calib["class_qhat"])[None, :]
    elif mode == "riskgroup":
        sets = scores <= np.asarray(calib["group_qhat"])[None, :]
    else:
        raise ValueError(f"Unknown conformal mode: {mode}")
    # Never return an empty set: fall back to the top-1 class.
    empty = ~sets.any(axis=1)
    if empty.any():
        sets[empty, np.argmax(proba[empty], axis=1)] = True
    return sets


def refer_to_advisor(sets: np.ndarray) -> np.ndarray:
    """Referral rule: flag a student whenever F or D is a plausible grade."""
    return sets[:, list(AT_RISK_CLASSES)].any(axis=1)
