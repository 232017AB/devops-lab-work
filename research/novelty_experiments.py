"""Experiments for the novelty: stage-wise early warning + conformal at-risk referral.

Data: the real UCI/Kaggle Student Performance data (archive/student-mat.csv +
archive/student-por.csv, 1,044 rows). The 100k synthetic expansion is NOT used here
because near-duplicate synthetic rows would leak between train and test.

Protocol (repeated over N_SEEDS random seeds, mean +/- std reported):
  * Pre-processing as in Wan et al. (2026): dedupe, median impute, IQR outlier removal on
    age/absences, G3 -> 5 grade classes.
  * Stratified split 60% train / 20% calibration / 20% test.
  * SMOTE on the training split only (calibration and test keep the real distribution,
    which conformal validity requires).
  * Models: KNN, SVM, XGBoost, DNN (MLP), Hybrid (0.7 XGB + 0.3 DNN soft voting).
  * Each model is trained at Stage 0, 1 and 2.
  * Conformal layer (LAC score, marginal and Mondrian) on the Hybrid ensemble.

Run:  .venv/Scripts/python.exe research/novelty_experiments.py
Outputs go to research/results/.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.svm import SVC
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from ml_core import (  # noqa: E402
    AT_RISK_CLASSES,
    GRADE_SHORT,
    STAGES,
    SoftVotingHybrid,
    add_engineered,
    build_preprocessor,
    calibrate_lac,
    discretize_g3,
    prediction_sets,
    refer_to_advisor,
)

warnings.filterwarnings("ignore")

N_SEEDS = 10
ALPHAS = [0.05, 0.10, 0.20]
MAIN_ALPHA = 0.10
OUT = ROOT / "research" / "results"


# ----------------------------------------------------------------------------- data
def load_real_data() -> pd.DataFrame:
    mat = pd.read_csv(ROOT / "archive/student-mat.csv", sep=";")
    por = pd.read_csv(ROOT / "archive/student-por.csv", sep=";")
    df = pd.concat([mat, por], ignore_index=True)
    for col in ("G1", "G2", "G3"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    n_raw = len(df)
    df = df.drop_duplicates()
    num = df.select_dtypes(include=[np.number]).columns
    df[num] = df[num].fillna(df[num].median())
    mask = pd.Series(True, index=df.index)
    for col in ("age", "absences"):
        q1, q3 = df[col].quantile([0.25, 0.75])
        iqr = q3 - q1
        mask &= df[col].between(q1 - 1.5 * iqr, q3 + 1.5 * iqr)
    df = df.loc[mask].copy()
    df["target"] = discretize_g3(df["G3"])
    df = add_engineered(df)
    print(f"Real data: {n_raw} raw rows -> {len(df)} after cleaning")
    print("Class counts (F,D,C,B,A):", df["target"].value_counts().sort_index().tolist())
    return df


# --------------------------------------------------------------------------- models
def make_models(seed: int) -> dict:
    """Hyperparameters follow the Dataset 1 optimal values in Table 4 of the base paper."""
    xgb = XGBClassifier(
        max_depth=4,
        min_child_weight=4,
        gamma=0.1004,
        reg_alpha=1.4825,
        reg_lambda=1.4571,
        learning_rate=0.0473,
        n_estimators=300,
        eval_metric="mlogloss",
        random_state=seed,
        n_jobs=-1,
    )
    # DNN: 3 hidden layers (64-32-16) with L2 penalty and early stopping.
    # scikit-learn MLP is used instead of Keras (no dropout layer; L2 + early stopping regularise).
    dnn = MLPClassifier(
        hidden_layer_sizes=(64, 32, 16),
        alpha=0.03,
        learning_rate_init=8e-4,
        max_iter=600,
        early_stopping=True,
        validation_fraction=0.1,
        n_iter_no_change=25,
        random_state=seed,
    )
    return {
        "KNN": KNeighborsClassifier(n_neighbors=3, weights="distance", metric="manhattan"),
        "SVM": SVC(C=9.6954, kernel="rbf", gamma="auto", probability=True, random_state=seed),
        "XGBoost": xgb,
        "DNN": dnn,
        "Hybrid": SoftVotingHybrid([("xgb", xgb), ("dnn", dnn)], weights=[0.7, 0.3]),
    }


def point_metrics(y_true, y_pred) -> dict:
    risk_true = np.isin(y_true, AT_RISK_CLASSES)
    risk_pred = np.isin(y_pred, AT_RISK_CLASSES)
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision_macro": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_weighted": f1_score(y_true, y_pred, average="weighted", zero_division=0),
        "atrisk_recall": recall_score(risk_true, risk_pred, zero_division=0),
        "atrisk_precision": precision_score(risk_true, risk_pred, zero_division=0),
        "flag_rate": float(risk_pred.mean()),
    }


def conformal_metrics(y_true, sets) -> dict:
    y_true = np.asarray(y_true)
    covered = sets[np.arange(len(y_true)), y_true]
    risk_true = np.isin(y_true, AT_RISK_CLASSES)
    refer = refer_to_advisor(sets)
    out = {
        "coverage": float(covered.mean()),
        "avg_set_size": float(sets.sum(axis=1).mean()),
        "singleton_rate": float((sets.sum(axis=1) == 1).mean()),
        "coverage_atrisk": float(covered[risk_true].mean()) if risk_true.any() else np.nan,
        "atrisk_recall": float(refer[risk_true].mean()) if risk_true.any() else np.nan,
        "atrisk_precision": float(risk_true[refer].mean()) if refer.any() else np.nan,
        "flag_rate": float(refer.mean()),
    }
    for k, g in enumerate(GRADE_SHORT):
        m = y_true == k
        out[f"coverage_{g}"] = float(covered[m].mean()) if m.any() else np.nan
    return out


# ----------------------------------------------------------------------------- main
def run() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load_real_data()
    y_all = df["target"].to_numpy()

    point_rows, conf_rows = [], []
    t0 = time.time()
    for seed in range(N_SEEDS):
        idx = np.arange(len(df))
        idx_tr, idx_tmp = train_test_split(idx, test_size=0.4, stratify=y_all, random_state=seed)
        idx_cal, idx_te = train_test_split(
            idx_tmp, test_size=0.5, stratify=y_all[idx_tmp], random_state=seed
        )
        for stage, spec in STAGES.items():
            feats = spec["model"]
            X = df[feats]
            pre = build_preprocessor(feats).fit(X.iloc[idx_tr])
            X_tr = pre.transform(X.iloc[idx_tr])
            X_cal = pre.transform(X.iloc[idx_cal])
            X_te = pre.transform(X.iloc[idx_te])
            X_bal, y_bal = SMOTE(random_state=seed).fit_resample(X_tr, y_all[idx_tr])
            y_cal, y_te = y_all[idx_cal], y_all[idx_te]

            for name, model in make_models(seed).items():
                t = time.time()
                model.fit(X_bal, y_bal)
                fit_s = time.time() - t
                y_pred = model.predict(X_te)
                row = {"seed": seed, "stage": stage, "model": name, "fit_seconds": fit_s}
                row.update(point_metrics(y_te, y_pred))
                point_rows.append(row)

                if name in ("Hybrid", "XGBoost"):
                    cal_p = model.predict_proba(X_cal)
                    te_p = model.predict_proba(X_te)
                    for alpha in ALPHAS:
                        calib = calibrate_lac(cal_p, y_cal, alpha)
                        for mode in ("marginal", "mondrian", "riskgroup"):
                            sets = prediction_sets(te_p, calib, mode)
                            crow = {
                                "seed": seed,
                                "stage": stage,
                                "model": name,
                                "alpha": alpha,
                                "mode": mode,
                            }
                            crow.update(conformal_metrics(y_te, sets))
                            conf_rows.append(crow)
        print(f"seed {seed} done ({time.time() - t0:.0f}s)")

    point = pd.DataFrame(point_rows)
    conf = pd.DataFrame(conf_rows)
    point.to_csv(OUT / "point_metrics_raw.csv", index=False)
    conf.to_csv(OUT / "conformal_metrics_raw.csv", index=False)

    metric_cols = [c for c in point.columns if c not in ("seed", "stage", "model")]
    point_summary = point.groupby(["stage", "model"])[metric_cols].agg(["mean", "std"])
    point_summary.to_csv(OUT / "point_metrics_summary.csv")

    conf_cols = [c for c in conf.columns if c not in ("seed", "stage", "model", "alpha", "mode")]
    conf_summary = conf.groupby(["model", "alpha", "mode", "stage"])[conf_cols].agg(["mean", "std"])
    conf_summary.to_csv(OUT / "conformal_metrics_summary.csv")

    write_markdown(point, conf, len(df))
    print(f"\nResults written to {OUT}")


def fmt(series: pd.Series, pct: bool = True) -> str:
    m, s = series.mean(), series.std()
    return f"{m * 100:.2f} ± {s * 100:.2f}" if pct else f"{m:.2f} ± {s:.2f}"


def write_markdown(point: pd.DataFrame, conf: pd.DataFrame, n_rows: int) -> None:
    lines = [
        "# Novelty experiment results",
        "",
        f"Real data, n = {n_rows} after cleaning; {N_SEEDS} seeds; split 60/20/20 "
        "(train/calibration/test); SMOTE on train only. Values are mean ± std (%).",
        "",
        "## Table A - Point prediction by stage",
        "",
        "| Stage | Model | Accuracy | Macro F1 | Macro Recall | At-risk Recall | At-risk Precision |",
        "|---|---|---|---|---|---|---|",
    ]
    for stage in STAGES:
        for model in ["KNN", "SVM", "XGBoost", "DNN", "Hybrid"]:
            g = point[(point.stage == stage) & (point.model == model)]
            lines.append(
                f"| {stage} | {model} | {fmt(g.accuracy)} | {fmt(g.f1_macro)} | "
                f"{fmt(g.recall_macro)} | {fmt(g.atrisk_recall)} | {fmt(g.atrisk_precision)} |"
            )

    lines += [
        "",
        f"## Table B - Conformal Hybrid ensemble (alpha = {MAIN_ALPHA}, target coverage "
        f"{int((1 - MAIN_ALPHA) * 100)}%)",
        "",
        "| Stage | Mode | Coverage | Cov. at-risk (F+D) | Cov. F | Cov. D | Avg set size | Singleton rate | "
        "At-risk Recall (referral) | Referral rate |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for stage in STAGES:
        for mode in ("marginal", "mondrian", "riskgroup"):
            g = conf[
                (conf.model == "Hybrid")
                & (conf.stage == stage)
                & (conf["mode"] == mode)
                & np.isclose(conf.alpha, MAIN_ALPHA)
            ]
            lines.append(
                f"| {stage} | {mode} | {fmt(g.coverage)} | {fmt(g.coverage_atrisk)} | {fmt(g.coverage_F)} | "
                f"{fmt(g.coverage_D)} | {fmt(g.avg_set_size, pct=False)} | {fmt(g.singleton_rate)} | "
                f"{fmt(g.atrisk_recall)} | {fmt(g.flag_rate)} |"
            )

    lines += [
        "",
        "## Table C - At-risk detection: point prediction vs conformal referral (Hybrid)",
        "",
        "| Stage | Point at-risk recall | Risk-group referral recall | Point flag rate | Referral rate |",
        "|---|---|---|---|---|",
    ]
    for stage in STAGES:
        p = point[(point.stage == stage) & (point.model == "Hybrid")]
        c = conf[
            (conf.model == "Hybrid")
            & (conf.stage == stage)
            & (conf["mode"] == "riskgroup")
            & np.isclose(conf.alpha, MAIN_ALPHA)
        ]
        lines.append(
            f"| {stage} | {fmt(p.atrisk_recall)} | {fmt(c.atrisk_recall)} | "
            f"{fmt(p.flag_rate)} | {fmt(c.flag_rate)} |"
        )

    lines += [
        "",
        "## Table D - Alpha sweep (Hybrid, risk-group conditional)",
        "",
        "| Stage | alpha | Coverage | Avg set size | At-risk recall | Referral rate |",
        "|---|---|---|---|---|---|",
    ]
    for stage in STAGES:
        for alpha in ALPHAS:
            g = conf[
                (conf.model == "Hybrid")
                & (conf.stage == stage)
                & (conf["mode"] == "riskgroup")
                & np.isclose(conf.alpha, alpha)
            ]
            lines.append(
                f"| {stage} | {alpha} | {fmt(g.coverage)} | {fmt(g.avg_set_size, pct=False)} | "
                f"{fmt(g.atrisk_recall)} | {fmt(g.flag_rate)} |"
            )
    (OUT / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    meta = {"n_rows": n_rows, "n_seeds": N_SEEDS, "alphas": ALPHAS, "split": "60/20/20"}
    (OUT / "run_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run()
