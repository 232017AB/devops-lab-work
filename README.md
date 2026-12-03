# Student Performance Prediction — Full-Stack ML & CI/CD Application

A full-stack machine learning application predicting secondary/higher-education student final grade tiers (**A–F**) and identifying at-risk students (Grades **F** and **D**) using **Flask**, **Angular**, **GitHub Actions**, and **GitHub Pages**.

## Model Provenance & Task
- **Problem Type:** 5-class classification (`0`: F [0–7], `1`: D [8–9], `2`: C [10–12], `3`: B [13–15], `4`: A [16–20])
- **Reference Study:** Wan et al. (2026), *"Hybrid Soft Voting Ensemble of XGBoost and DNN for At-Risk Student Performance Prediction"*, *Journal of Computer Science*, `jcssp.2026.1620.1635.pdf`
- **Source Datasets:** `archive/student-mat.csv` (395 rows) + `archive/student-por.csv` (649 rows) merged to 1,044 instances and expanded synthetically to 100,000 rows (`students_data.csv`, ignored in Git due to size).
- **Trained Artifacts:** `train_models.py` trains `XGBoost` (`xgboost_model.pkl`) and `KNN` (`knn_model.pkl`). `backend/models/model_bundle.joblib` packages the fitted `OrdinalEncoder` + `StandardScaler` + `XGBClassifier` pipeline.

## Input Schema (10 Raw Features → 11 Model Features)
| Feature | Type | Range / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `Medu` | number | `0–4` | Mother's education level |
| `Fedu` | number | `0–4` | Father's education level |
| `reason` | category | `course`, `home`, `reputation`, `other` | Reason to choose school |
| `studytime` | number | `1–4` | Weekly study time tier |
| `failures` | number | `0–3` | Past class failures |
| `Dalc` | number | `1–5` | Workday alcohol consumption |
| `Walc` | number | `1–5` | Weekend alcohol consumption |
| `absences` | number | `0–75` | School absences |
| `G1` | number | `0–20` | First-period grade |
| `G2` | number | `0–20` | Second-period grade |

*Engineered feature computed automatically in the backend:* `G1_G2 = G1 * G2`.

## Verified Environment
- **Python:** `3.14.3` (`.venv`)
- **Node.js / npm:** `v24.13.1` / `11.8.0`
- **Angular CLI:** `21.2.28`
- **Git:** `2.53.0.windows.1`

## Local Setup & Run Instructions

### 1. Backend Setup
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\test_pipeline.py
```

### 2. Terminal 1 — Start Flask API (`http://127.0.0.1:5000`)
```powershell
.\.venv\Scripts\python.exe backend\app.py
```

### 3. Terminal 2 — Start Angular Frontend (`http://localhost:4200`)
```powershell
cd frontend
npm.cmd install
npx.cmd ng serve --open --proxy-config proxy.conf.json
```

### 4. Terminal 3 — Run Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v backend\tests
.\.venv\Scripts\python.exe backend\test_api.py
```

## CI/CD & Deployment Limitations
- **GitHub Actions CI (`.github/workflows/ci.yml`):** Runs `pytest` on `backend/tests` and builds the Angular frontend (`npm run build`), uploading the `angular-build` artifact.
- **GitHub Pages (`.github/workflows/pages.yml`):** Publishes the **static Angular interface only**. GitHub Pages does not execute Python/Flask or host model inference; live predictions require running Flask and Angular locally.

## Disclaimer
Research and teaching prototype only. Predictions are statistical estimates for educational experimentation and must not be used as conclusive academic or clinical evaluations.
