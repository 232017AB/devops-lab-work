# Student Performance Prediction — Stage-wise Conformal Early Warning (Full-Stack ML + DevOps)

A full-stack machine learning application that predicts student final grade tiers (**A–F**) and flags at-risk students (Grades **F** and **D**). Built with **Flask**, a **PHP REST API gateway**, **Angular**, **Docker / Docker Compose**, and **GitHub Actions** (Lab 13).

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

## PHP backend API (`php-backend/`)
The ML model is a Python XGBoost + DNN bundle (`model_bundle.joblib`), which PHP cannot load. So the PHP service is a **REST API gateway** in front of the Flask ML service. It validates input with the same schema as Flask, forwards predictions, and keeps a **prediction history in SQLite** for advisors.

Stack: PHP 8.4 + Apache (`php:8.4-apache`), PDO SQLite, cURL. No framework or Composer needed. Runs on **http://localhost:8080**.

| Method | Path | Purpose |
| :--- | :--- | :--- |
| GET | `/api/hello` | Connectivity check |
| GET | `/health` | PHP, SQLite and ML-service status (`ok` / `degraded`) |
| GET | `/stages` | Stages (proxied from Flask) |
| POST | `/predict` | Validate → Flask `/predict` → store → returns the result plus `id` (HTTP 201) |
| GET | `/predictions` | History, newest first. `?limit=1..200`, `?risk_level=high\|possible\|low` |
| GET | `/predictions/{id}` | One stored prediction (input + full result) |
| DELETE | `/predictions/{id}` | Delete a stored prediction |
| GET | `/stats` | Total, referral rate, counts by risk level / stage / grade |

```bash
curl -X POST http://localhost:8080/predict -H "Content-Type: application/json" -d @backend/test_payload.json
curl http://localhost:8080/predictions?risk_level=high
curl http://localhost:8080/stats
```

Configuration (env vars, set in `compose.yaml`): `ML_SERVICE_URL` (default `http://backend:5000`), `DB_PATH`, `CORS_ORIGINS`. The SQLite file lives in the `php-data` Docker volume, so history survives restarts.

Unit tests (no dependencies): `php php-backend/tests/ValidatorTest.php`

## One-command setup on another PC
Needs Docker Desktop (Windows/macOS) or Linux, plus Git. On Windows run it from **Git Bash**:
```bash
curl -fsSL https://raw.githubusercontent.com/232017AB/devops-lab-work/main/setup.sh -o setup.sh
bash setup.sh
```
The script checks git and Docker (installs Docker Engine on Linux, starts Docker Desktop if it is closed), clones or updates the repo, builds all three images and starts the containers. They then show up in Docker Desktop as the `devops-lab-work` project.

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
- Frontend: http://localhost:4200 · Flask: http://localhost:5000/api/hello · PHP: http://localhost:8080/api/hello
- Background mode: `docker compose up -d`, then `docker compose ps`
- Stop: `docker compose down`

The Angular image is a **multi-stage build** (Node compiles the bundle, a small nginx image serves it on port 4200). All three images have a `HEALTHCHECK`; the PHP gateway waits for Flask to be healthy, and the frontend waits for the backend to be healthy (`depends_on: condition: service_healthy`).

## Deploy on AWS EC2
See [`deploy/README.md`](deploy/README.md): launch Ubuntu 24.04 with [`deploy/ec2-user-data.sh`](deploy/ec2-user-data.sh) as user data, open ports 4200/5000/8080, then browse to `http://<EC2_PUBLIC_IP>:4200`.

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
CI is decoupled: each part has its own workflow, so a failure is reported against the part that broke.
- **`backend-ci.yml`:** Flask ML job (`compileall` on backend and research code, `pytest` on `backend/tests`) and PHP API job (lint + validator unit tests).
- **`frontend-ci.yml`:** Angular production build, uploaded as an artifact.
- **`integration-e2e.yml` (quality gate):** builds all three images with `docker compose build`, starts the stack, smoke-tests `/api/hello`, `/health`, Stage 0 and Stage 2 `/predict`, the CORS header, the PHP gateway (`/health`, `/predict`, `/predictions`, `/stats`, 400 on bad input), and the Angular UI, then shuts it down.
- **`pages.yml`:** publishes the static Angular UI only. GitHub Pages cannot run Flask, so predictions need the local or Docker setup.

A green Docker build proves that the configured images build and start. It does not prove model accuracy, production readiness, or deployment. Images are not pushed to a registry.

## Disclaimer
Research and teaching prototype only. Predictions are statistical estimates for educational experimentation and must not be used as conclusive academic evaluations.
