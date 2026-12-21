# Capstone Video: Script & Shot List

**Capstone:** End-to-End DevOps & Research Deployment Pipeline
**Project:** Student Performance Prediction, Stage-wise Conformal Early Warning
**Structure:** Intro, then one chapter per capstone step (1–8), then Research Impact. About 13–15 minutes.
**Recording tips:** 1080p, editor/terminal font at 16–18 pt, close unrelated tabs. Put a title card with the step number and name (e.g. "Step 5: Docker & Compose") at the start of each chapter, matching the capstone poster.

---

## Coverage check: is each step ready to film?

| # | Capstone step | What the project has | Status |
|---|---|---|---|
| 1 | Research & dataset | Base paper PDF, UCI data in `archive/`, baseline + novel model, `research/results/RESULTS.md` | ✅ |
| 2 | Multi-tech stack | PHP REST API (mandatory) + Angular UI + Flask ML, CORS | ✅ |
| 3 | Git & GitHub | Branches `main`, `develop`, `feature/*`; PRs #1, #2; `.gitignore`; `.env.example` | ✅ (latest changes need committing) |
| 4 | Decoupled & E2E CI | `backend-ci.yml`, `frontend-ci.yml`, `integration-e2e.yml`, `pages.yml` | ✅ |
| 5 | Docker & Compose | 3 Dockerfiles with health checks, `.dockerignore`, multi-stage Angular image (Node → nginx), one `compose.yaml` | ✅ |
| 6 | AWS EC2 | `early-warning-server` (Ubuntu, t3.small, ap-south-1) at http://13.203.201.46:4200; `deploy/` guide + user-data script | ✅ |
| 7 | Ansible | `ansible/inventory.ini`, `ansible/install_monitoring.yml`; verified on EC2 (2nd run `changed=0`) | ✅ |
| 8 | LaTeX paper | `paper/main.tex` + `paper/main.pdf` (compiled with Tectonic) | ✅ in repo; upload to Overleaf |

---|---|---|---|
| 1 | Research & dataset | Base paper PDF, UCI data in `archive/`, baseline + novel model, `research/results/RESULTS.md` | ✅ Ready |
| 2 | Multi-tech stack | PHP REST API (mandatory) + Angular UI + Flask ML, CORS | ✅ Ready |
| 3 | Git & GitHub | Branches `main`, `develop`, `feature/*`; PRs #1, #2; `.gitignore`; `.env.example` | ⚠️ `.env.example` + Ansible files staged, **not committed/pushed yet** |
| 4 | Decoupled & E2E CI | `ci.yml` (backend, php-backend, frontend as separate jobs), `docker-build.yml` (E2E smoke test), `pages.yml` | ⚠️ Poster names `backend-ci.yml`, `frontend-ci.yml`, `integration-e2e.yml` as **separate workflow files** |
| 5 | Docker & Compose | 3 Dockerfiles, `.dockerignore` each, one `compose.yaml`, health checks | ⚠️ **No multi-stage builds** (all Dockerfiles have one `FROM`) |
| 6 | AWS EC2 deploy | Only a comment in `.env.example` | ❌ **Not done.** Also blocked by a bug: the Angular app disables predictions on any host that isn't `localhost` (`frontend/src/app/app.ts:16`) |
| 7 | Ansible | `ansible/inventory.ini`, `ansible/install_monitoring.yml` (idempotent install + verify) | ✅ Ready (commit it). Delete stray copy in `php-backend/public/ansible/` |
| 8 | Overleaf LaTeX paper | Nothing in repo | ❌ **Not done.** Needs `paper/` with `.tex` source + PDF |

---

## Before you record

1. Start **Docker Desktop**; run `docker compose up --build -d`; `docker compose ps` should show 3 **healthy** containers.
2. Browser tabs: http://localhost:4200 · http://localhost:5000/health · http://localhost:8080/health · GitHub repo (Actions, Branches, Pull requests) · AWS EC2 console · Overleaf project.
3. VS Code open on: `README.md`, `backend/ml_core.py`, `research/results/RESULTS.md`, `php-backend/public/index.php`, Dockerfiles, `compose.yaml`, `.github/workflows/`, `ansible/`.
4. Terminal ready: Git Bash (curl demos), an SSH session to EC2, WSL/Linux for Ansible.

---

## Intro (0:00–0:45)

**Show:** Capstone poster, then this architecture slide.

```
Browser ──► Angular UI (4200) ──► Flask ML API (5000) ◄── XGBoost+DNN hybrid + conformal layer
Clients ──► PHP REST gateway (8080) ──► Flask ──► SQLite history (Docker volume)
GitHub Actions: CI ─► E2E Docker test ─► Pages      AWS EC2 runs the stack · Ansible configures it
```

**Say:**
> "This capstone takes our semester research, predicting which students are at risk of failing, all the way to production and publication. It covers the research and dataset, a multi-technology stack with a mandatory PHP API, Git and GitHub, decoupled CI with an end-to-end quality gate, Docker, deployment on AWS EC2, Ansible automation, and a journal paper written in LaTeX on Overleaf. I'll go through each of the eight steps in order."

---

## Step 1: Understand Research & Dataset (0:45–3:00)

**Show:** `jcssp.2026.1620.1635.pdf`, `archive/student-mat.csv`, README "Research novelty", `backend/ml_core.py`, `RESULTS.md`.

**Say:**
> "**Baseline:** Wan et al. 2026, a soft-voting hybrid of 70% XGBoost and 30% deep neural network that predicts grades A to F.
> **Dataset:** the real UCI student performance data, Maths plus Portuguese, 1,044 students, 989 after cleaning. 60/20/20 train/calibration/test, SMOTE on training only, averaged over 10 random seeds so the results are reproducible.
> **Novel model, part A: stage-wise early warning.** The baseline needs both period grades, which arrive late. We train three stages: semester start with background features only, after the first grade, and after the second grade.
> **Part B: conformal prediction.** Each student gets a *set* of plausible grades with a 90% coverage guarantee, calibrated separately for at-risk students. If F or D is in the set, the student is referred to an advisor."

**Point at the results:**
- Table A: Hybrid accuracy 37% → 60% → **74.4%** across stages; best model at Stage 2.
- Table C: plain at-risk recall 42% / 77% / 82% → **conformal referral ~99% at every stage**.
- Trade-off, stated honestly: the referral rate is 99% at semester start and falls to 49% and then 38% as grades arrive.

**Show:** `research/novelty_experiments.py` and `research/build_model_bundle.py`: "one command regenerates every table and the deployed model."

---

## Step 2: Multi-Tech Stack (3:00–5:00)

**Show:** folders `backend/` (Python Flask), `php-backend/` (PHP 8.4), `frontend/` (Angular 21).

**Say:**
> "Three technologies. The ML model is Python, which PHP can't load, so the **mandatory PHP backend** is a REST API gateway. It validates input, calls Flask, stores every prediction in SQLite, and adds history and statistics endpoints for advisors. The **Angular** dashboard is the user interface."

**Demo: Angular (http://localhost:4200):**
1. **Connect to Flask Backend** → "Hello from Flask Backend!" (proves CORS works).
2. **Load Sample Student**, clear G1 and G2 → run → Stage 0, large prediction set, referral.
3. Add G1 → Stage 1; add G2 → Stage 2. The set shrinks each time.
4. Strong student (failures 0, studytime 4, G1 16, G2 17) → "No referral".

**Demo: PHP REST API (Git Bash):**
```bash
curl http://localhost:8080/health
curl -X POST http://localhost:8080/predict -H "Content-Type: application/json" -d @backend/test_payload.json
curl "http://localhost:8080/predictions?risk_level=high"
curl http://localhost:8080/stats
curl -i -X POST http://localhost:8080/predict -H "Content-Type: application/json" -d '{"Medu":9}'   # 400
curl -i -H "Origin: http://localhost:4200" http://localhost:8080/api/hello | grep -i access-control   # CORS
```

---

## Step 3: Git & GitHub Repo (5:00–6:00)

**Show:** GitHub → Branches (`main`, `develop`, `feature/ansible-aws`, `feature/env-and-compose`), Pull requests (#1 Lab 13 Docker/conformal, #2 PHP gateway), Commits, then `.gitignore` and `.env.example`.

**Say:**
> "We used feature branches merged through pull requests, so every change was reviewed and has history. `.gitignore` keeps out virtual environments, node_modules, build outputs, the large synthetic dataset and any real `.env` file. `.env.example` documents the one setting that changes between laptop and cloud, the allowed CORS origins, without committing secrets. The source code, the real dataset and the trained model bundle are all versioned."

---

## Step 4: Decoupled & E2E CI (6:00–7:30)

**Show:** GitHub → Actions; open a green run of each workflow; then the YAML files.

**Say:**
> "CI is decoupled: the backend, the PHP API and the frontend are checked independently, so a failure points straight at the part that broke. The backend gets a syntax check and pytest, PHP gets lint and validator unit tests, and Angular gets a production build. Then the **end-to-end quality gate** builds all three Docker images, starts the whole stack, and smoke-tests it through real HTTP: Stage 0 and Stage 2 predictions, the CORS headers, the PHP gateway storing to SQLite, bad input returning 400, and the Angular page loading. If any of it fails, it prints the container logs."

*(If the workflows get split into `backend-ci.yml` / `frontend-ci.yml` / `integration-e2e.yml`, show three separate entries in the Actions sidebar here.)*

---

## Step 5: Docker & Compose (7:30–8:45)

**Show:** each `Dockerfile` and `.dockerignore`, `compose.yaml`, Docker Desktop with 3 healthy containers, then `setup.sh`.

**Say:**
> "Each service has its own image: Python 3.14 slim, PHP 8.4 with Apache, and Node 24. The `.dockerignore` files keep virtual environments and node_modules out of the build context. Flask and PHP have health checks, and Compose uses `service_healthy` so nothing starts until the ML service is actually ready. A single `docker compose up --build` runs the whole system, and `setup.sh` does it on a fresh PC in one command."

*(If the frontend is made multi-stage, e.g. Node build stage → nginx runtime stage, show the two `FROM` lines and the smaller image size in `docker images`.)*

---

## Step 6: Deploy on AWS EC2 (8:45–10:30)

**Show (in order):**
1. EC2 console → Ubuntu instance running, public IPv4.
2. Security group inbound rules: 22 (your IP only), 4200, 5000, 8080.
3. SSH terminal: `docker --version`, `docker compose version`.
4. `cat .env` → `CORS_ORIGINS=http://<EC2_PUBLIC_IP>:4200`, then `docker compose up -d --build` and `docker compose ps`.
5. On your own laptop's browser: `http://<EC2_PUBLIC_IP>:4200` → run a prediction live; `http://<EC2_PUBLIC_IP>:8080/stats`.

**Say:**
> "For public access we deployed to an Ubuntu EC2 instance. The security group opens only the ports the app needs, and SSH is restricted to our IP. We installed Docker and Compose, cloned the repo, and set the CORS origin to the public IP in `.env`. The same compose file then runs unchanged in the cloud, so external reviewers can use it from any browser."

---

## Step 7: Ansible Automation (10:30–11:30)

**Show:** `ansible/inventory.ini`, `ansible/install_monitoring.yml`, then run it **twice** (on EC2 or WSL):

```bash
ansible-galaxy collection install community.docker
ansible-playbook -i ansible/inventory.ini ansible/install_monitoring.yml   # 1st run: changed=3
ansible-playbook -i ansible/inventory.ini ansible/install_monitoring.yml   # 2nd run: changed=0
docker exec -it early-warning-backend htop
```

**Say:**
> "The inventory lists the three containers, and Ansible reaches them through the Docker connection plugin, with no SSH inside the containers. The playbook installs htop, curl and net-tools only where they're missing, handles both Debian-based and Alpine images, and then verifies them. Running it again changes nothing. That's idempotent configuration across every container."

---

## Step 8: Overleaf LaTeX Paper (11:30–12:45)

**Show:** Overleaf project → journal template → scroll: abstract, method (stages + conformal), results tables, **Reproducibility & DevOps** section → compiled PDF. Then GitHub `paper/` folder with `.tex` + PDF.

**Say:**
> "The research is written up as a journal manuscript in the target journal's LaTeX format on Overleaf. Besides the method and results, it has a Reproducibility and DevOps section covering the fixed seeds, the public dataset, the Docker images, CI, and the public deployment, so reviewers can rerun everything. The LaTeX source and the compiled PDF are committed to GitHub next to the code."

---

## Research Impact & close (12:45–13:45)

**Show:** the poster's "Research → GitHub & CI/CD → AWS & Ansible → Journal Paper" flow.

**Say:**
> "To summarise: we extended a published hybrid ensemble with stage-wise early warning and risk-group conformal prediction, raising at-risk detection to about 99% with a statistical coverage guarantee. We then shipped it as a tested, containerised, three-technology system, deployed on AWS, configured with Ansible, and written up for journal submission. It's a research prototype, so predictions support advisors rather than replace them. Thank you."

---

## Credits slide (group submission)
- Base full-stack ML app + CI + Pages workflows
- Lab 13 Docker/CI + stage-wise conformal early warning (PR #1)
- PHP REST API gateway, Docker setup, one-command installer (PR #2)
- Ansible automation, `.env.example`, AWS deployment
- LaTeX paper
