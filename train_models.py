"""Train XGBoost and KNN student grade classifiers on students_data.csv.

Follows the preprocessing, feature engineering, discretization, SMOTE balancing,
and Dataset 1 hyperparameters described in Wan et al. (2026)
`jcssp.2026.1620.1635.pdf`.
"""

import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.compose import ColumnTransformer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder, StandardScaler
from xgboost import XGBClassifier

RANDOM_STATE = 42
GRADE_LABELS = ["F (0)", "D (1)", "C (2)", "B (3)", "A (4)"]
BASE_FEATURES = [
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
MODEL_FEATURES = BASE_FEATURES + ["G1_G2"]


def discretize_g3(series: pd.Series) -> pd.Series:
    """Map numeric G3 (0-20) to 5 grade classes: 0=F, 1=D, 2=C, 3=B, 4=A."""
    bins = [-1, 7, 9, 12, 15, 20]
    labels = [0, 1, 2, 3, 4]
    return pd.cut(series, bins=bins, labels=labels).astype(int)


def remove_iqr_outliers(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Filter rows outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR] for the given columns."""
    mask = pd.Series(True, index=df.index)
    for col in cols:
        q1 = df[col].quantile(0.25)
        q3 = df[col].quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        mask &= (df[col] >= lower) & (df[col] <= upper)
    return df.loc[mask].copy()


def build_preprocessor() -> ColumnTransformer:
    """Create the encoding + scaling ColumnTransformer for the 11 features."""
    cat_cols = ["reason"]
    num_cols = [c for c in MODEL_FEATURES if c not in cat_cols]
    return ColumnTransformer(
        transformers=[
            (
                "cat",
                Pipeline(
                    steps=[
                        (
                            "encoder",
                            OrdinalEncoder(
                                handle_unknown="use_encoded_value",
                                unknown_value=-1,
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


def evaluate_model(name: str, pipe: Pipeline, X_val, y_val, X_test, y_test) -> dict:
    """Evaluate a fitted pipeline on validation and test splits."""
    val_pred = pipe.predict(X_val)
    test_pred = pipe.predict(X_test)
    metrics = {
        "val_acc": accuracy_score(y_val, val_pred),
        "test_acc": accuracy_score(y_test, test_pred),
        "test_prec_macro": precision_score(y_test, test_pred, average="macro"),
        "test_rec_macro": recall_score(y_test, test_pred, average="macro"),
        "test_f1_macro": f1_score(y_test, test_pred, average="macro"),
        "test_f1_weighted": f1_score(y_test, test_pred, average="weighted"),
    }
    print(f"\n=== {name} ===")
    print(
        f"Validation Accuracy : {metrics['val_acc']:.4f}\n"
        f"Test Accuracy       : {metrics['test_acc']:.4f}\n"
        f"Test Precision (M)  : {metrics['test_prec_macro']:.4f}\n"
        f"Test Recall (M)     : {metrics['test_rec_macro']:.4f}\n"
        f"Test F1-Score (M)   : {metrics['test_f1_macro']:.4f}\n"
        f"Test F1-Score (W)   : {metrics['test_f1_weighted']:.4f}"
    )
    print(classification_report(y_test, test_pred, target_names=GRADE_LABELS, digits=4))
    return metrics


def main() -> None:
    data_path = Path("students_data.csv")
    df = pd.read_csv(data_path)
    print(f"Loaded {len(df):,} rows and {df.shape[1]} columns from {data_path}.")

    # Phase 2: Clean & discretize
    df = df.drop_duplicates().copy()
    num_cols_all = df.select_dtypes(include=[np.number]).columns
    df[num_cols_all] = df[num_cols_all].fillna(df[num_cols_all].median())
    df = remove_iqr_outliers(df, ["age", "absences"])
    df["target"] = discretize_g3(df["G3"])
    print(f"After deduplication and IQR filtering (age, absences): {len(df):,} rows.")

    # Phase 3: Feature selection + G1_G2 interaction term
    df["G1_G2"] = df["G1"] * df["G2"]
    X = df[MODEL_FEATURES].copy()
    y = df["target"].copy()

    # Phase 4: 70% train / 10% validation / 20% test stratified split
    X_train_val, X_test, y_train_val, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_val,
        y_train_val,
        test_size=0.125,  # 0.125 * 0.80 = 0.10 of total
        stratify=y_train_val,
        random_state=RANDOM_STATE,
    )
    print(f"Splits -> Train: {len(X_train):,}, Val: {len(X_val):,}, Test: {len(X_test):,}")

    # Preprocess and balance training data with SMOTE
    preprocessor = build_preprocessor()
    X_train_proc = preprocessor.fit_transform(X_train)
    smote = SMOTE(random_state=RANDOM_STATE)
    X_train_bal, y_train_bal = smote.fit_resample(X_train_proc, y_train)
    print(f"After SMOTE on train split: {len(X_train_bal):,} samples.")

    # 1. XGBoost (Dataset 1 optimal hyperparameters from Table 4)
    xgb_clf = XGBClassifier(
        max_depth=4,
        min_child_weight=4,
        gamma=0.1004,
        reg_alpha=1.4825,
        reg_lambda=1.4571,
        learning_rate=0.0473,
        n_estimators=300,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        eval_metric="mlogloss",
    )
    xgb_clf.fit(X_train_bal, y_train_bal)
    xgb_pipe = Pipeline([("preprocessor", preprocessor), ("classifier", xgb_clf)])
    evaluate_model("XGBoost", xgb_pipe, X_val, y_val, X_test, y_test)

    # 2. KNN (Dataset 1 optimal hyperparameters from Table 4)
    knn_clf = KNeighborsClassifier(
        n_neighbors=3,
        weights="distance",
        metric="manhattan",
        n_jobs=-1,
    )
    knn_clf.fit(X_train_bal, y_train_bal)
    knn_pipe = Pipeline([("preprocessor", preprocessor), ("classifier", knn_clf)])
    evaluate_model("KNN", knn_pipe, X_val, y_val, X_test, y_test)

    # Save self-contained inference pipelines to .pkl
    xgb_path = Path("xgboost_model.pkl")
    knn_path = Path("knn_model.pkl")
    with open(xgb_path, "wb") as f:
        pickle.dump(xgb_pipe, f)
    with open(knn_path, "wb") as f:
        pickle.dump(knn_pipe, f)
    print(f"\nSaved models: {xgb_path} ({xgb_path.stat().st_size:,} bytes), {knn_path} ({knn_path.stat().st_size:,} bytes)")

    # Verify loading & predicting from saved .pkl files
    sample = X_test.iloc[:3]
    for path in (xgb_path, knn_path):
        with open(path, "rb") as f:
            loaded = pickle.load(f)
        preds = loaded.predict(sample)
        print(f"Verified {path}: sample predictions = {preds.tolist()} (actual = {y_test.iloc[:3].tolist()})")


if __name__ == "__main__":
    main()
