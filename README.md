# Student Performance Prediction — Stage-wise Conformal Early Warning (Full-Stack ML + DevOps)

A full-stack machine learning application that predicts student final grade tiers (**A–F**) and flags at-risk students (Grades **F** and **D**). Built with **Flask**, **Angular**, **Docker / Docker Compose**, and **GitHub Actions** (Lab 13).

## Research novelty (on top of the base paper)
Base paper: Wan et al. (2026), *"Hybrid Soft Voting Ensemble of XGBoost and DNN for At-Risk Student Performance Prediction"*, *Journal of Computer Science* (`jcssp.2026.1620.1635.pdf`).

1. **Stage-wise early warning (A).** The model is trained for three points in the semester:
   | Stage | When | Inputs |
   | :--- | :--- | :--- |
   | 0 | Semester start | `Medu, Fedu, reason, studytime, failures, Dalc, Walc, absences` |
   | 1 | After first period | Stage 0 + `G1` |
   | 2 | After second period (base-paper setting) | Stage 1 + `G2` + `G1_G2` |
2. **Conformal at-risk referral (B).** A split-conformal layer wraps the Hybrid ensemble (0.7 XGBoost + 0.3 DNN). Each student gets a *prediction set* of grades with a 90% coverage target. Thresholds are calibrated **per risk group** (F+D vs C+B+A), which guarantees coverage for at-risk students even though they are a minority. A student is **referred to an advisor** when F or D is in the set.

Experiment code: `research/novelty_experiments.py` → results in [`research/results/RESULTS.md`](research/results/RESULTS.md).
Shared model code: `backend/ml_core.py`. Deployed bundle: `research/build_model_bundle.py` → `backend/models/model_bundle.joblib`.

**Data:** experiments use the real data only: `archive/student-mat.csv` + `archive/student-por.csv` (1,044 rows; 989 after cleaning). The legacy `train_models.py` used a 100k synthetic expansion (`students_data.csv`, not in Git) and is kept for reference only.

## API
| Method | Path | Purpose |
| :--- | :--- | :--- |
| GET | `/api/hello` | Lab 13 connectivity check |
| GET | `/health` | Service and model status |
| GET | `/stages` | The three stages and their features |
| POST | `/predict` | Grade, probabilities, conformal set, referral |

`/predict` picks the stage automatically: no `G1`/`G2` → Stage 0; `G1` only → Stage 1; both → Stage 2. Example response fields: `prediction`, `stage`, `prediction_set`, `set_size`, `refer_to_advisor`, `risk_level` (`high` / `possible` / `low`).

## Input schema
| Feature | Type | Range / Allowed Values | Required |
| :--- | :--- | :--- | :--- |
| `Medu`, `Fedu` | number | `0–4` | yes |
| `reason` | category | `course`, `home`, `reputation`, `other` | yes |
| `studytime` | number | `1–4` | yes |
| `failures` | number | `0–3` | yes |
| `Dalc`, `Walc` | number | `1–5` | yes |
| `absences` | number | `0–75` | yes |
| `G1` | number | `0–20` | no (Stage ≥ 1) |
| `G2` | number | `0–20` | no (Stage 2, needs `G1`) |

## Run locally (without Docker)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\app.py
```
In a second terminal:
```powershell
cd frontend
npm install
npm start
```
Open http://localhost:4200. The browser calls Flask directly at http://localhost:5000 (CORS allows the Angular origin).

## Run with Docker Compose
```powershell
docker compose up --build
```
- Frontend: http://localhost:4200 · Backend: http://localhost:5000/api/hello
- Background mode: `docker compose up -d`, then `docker compose ps`
- Stop: `docker compose down`

The backend image has a `HEALTHCHECK`; the frontend waits for the backend to be healthy (`depends_on: condition: service_healthy`).

## Reproduce the research results
```powershell
.\.venv\Scripts\python.exe research\novelty_experiments.py
.\.venv\Scripts\python.exe research\build_model_bundle.py
```

## Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v backend\tests
.\.venv\Scripts\python.exe backend\test_pipeline.py
```

## CI/CD
- **`ci.yml`:** syntax check (`compileall`) on backend and research code, `pytest` on `backend/tests`, Angular production build.
- **`docker-build.yml` (Lab 13):** builds both images with `docker compose build`, starts the stack, smoke-tests `/api/hello`, `/health`, Stage 0 and Stage 2 `/predict`, the CORS header, and the Angular dev server, then shuts it down.
- **`pages.yml`:** publishes the static Angular UI only. GitHub Pages cannot run Flask, so predictions need the local or Docker setup.

A green Docker build proves that the configured images build and start. It does not prove model accuracy, production readiness, or deployment. Images are not pushed to a registry.

## Disclaimer
Research and teaching prototype only. Predictions are statistical estimates for educational experimentation and must not be used as conclusive academic evaluations.
