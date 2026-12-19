#!/usr/bin/env bash
# One-shot setup: gets the code, builds all Docker images and starts the containers.
# They then show up in Docker Desktop under the "devops-lab-work" project.
#
# Works on Windows (Git Bash), macOS and Linux.
#   Windows:  open "Git Bash", then:   bash setup.sh
#   macOS/Linux:                       bash setup.sh
#
# Optional overrides:  BRANCH=main  REPO_URL=...  TARGET_DIR=...  bash setup.sh

set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/232017AB/devops-lab-work.git}"
BRANCH="${BRANCH:-main}"
TARGET_DIR="${TARGET_DIR:-devops-lab-work}"

green() { printf '\033[32m%s\033[0m\n' "$*"; }
yellow() { printf '\033[33m%s\033[0m\n' "$*"; }
red() { printf '\033[31m%s\033[0m\n' "$*" >&2; }
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

case "$(uname -s)" in
  Linux*)               OS=linux ;;
  Darwin*)              OS=mac ;;
  MINGW*|MSYS*|CYGWIN*) OS=windows ;;
  *)                    OS=unknown ;;
esac

# ---------------------------------------------------------------- 1. git
step "Checking git"
if ! command -v git >/dev/null 2>&1; then
  if [ "$OS" = linux ] && command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update && sudo apt-get install -y git
  else
    red "git is not installed. Install it from https://git-scm.com/downloads and re-run this script."
    exit 1
  fi
fi
green "git: $(git --version)"

# ---------------------------------------------------------------- 2. docker
step "Checking Docker"
if ! command -v docker >/dev/null 2>&1; then
  if [ "$OS" = linux ]; then
    yellow "Docker not found - installing Docker Engine with the official script (needs sudo)..."
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker "$USER" || true
  else
    red "Docker Desktop is not installed."
    red "Download it from https://www.docker.com/products/docker-desktop/ , install, start it once, then re-run this script."
    exit 1
  fi
fi

# Start Docker Desktop if the engine isn't answering yet
DOCKER="docker"
if ! docker info >/dev/null 2>&1; then
  yellow "Docker engine is not running - trying to start it..."
  case "$OS" in
    windows) "/c/Program Files/Docker/Docker/Docker Desktop.exe" >/dev/null 2>&1 & ;;
    mac)     open -a Docker ;;
    linux)   sudo systemctl start docker 2>/dev/null || systemctl --user start docker-desktop 2>/dev/null || true ;;
  esac
  for _ in $(seq 1 60); do
    docker info >/dev/null 2>&1 && break
    sudo -n docker info >/dev/null 2>&1 && DOCKER="sudo docker" && break
    sleep 3
  done
fi
if ! $DOCKER info >/dev/null 2>&1; then
  red "Docker engine still isn't running. Open Docker Desktop, wait until it says 'Engine running', then re-run."
  exit 1
fi
if ! $DOCKER compose version >/dev/null 2>&1; then
  red "'docker compose' is missing. Update Docker Desktop (or install the docker-compose-plugin package)."
  exit 1
fi
green "docker: $($DOCKER --version)"

# ---------------------------------------------------------------- 3. code
step "Getting the code"
if [ -f compose.yaml ] && [ -d php-backend ]; then
  yellow "Already inside the project folder - using it."
  git pull --ff-only origin "$BRANCH" || yellow "Could not pull latest changes, continuing with local copy."
elif [ -d "$TARGET_DIR/.git" ]; then
  cd "$TARGET_DIR"
  git fetch origin "$BRANCH"
  git checkout "$BRANCH"
  git pull --ff-only origin "$BRANCH"
else
  git clone --branch "$BRANCH" "$REPO_URL" "$TARGET_DIR"
  cd "$TARGET_DIR"
fi
green "Project folder: $(pwd)"

# ---------------------------------------------------------------- 4. build + run
step "Building Docker images (first run can take 5-15 minutes)"
$DOCKER compose build

step "Starting containers"
$DOCKER compose up -d --wait --wait-timeout 300 || {
  red "Some containers did not become healthy. Logs:"
  $DOCKER compose logs --tail 50
  exit 1
}

$DOCKER compose ps

step "Quick check"
curl -fsS http://localhost:8080/api/hello && echo || yellow "PHP API not answering yet."
curl -fsS http://localhost:5000/api/hello && echo || yellow "Flask API not answering yet."

cat <<EOF

$(green "All set! Containers are running and visible in Docker Desktop (project: $(basename "$(pwd)")).")

  Angular frontend : http://localhost:4200
  PHP backend API  : http://localhost:8080      (try /api/hello, /health, /predictions, /stats)
  Flask ML service : http://localhost:5000

  Stop    : docker compose down
  Restart : docker compose up -d
  Logs    : docker compose logs -f php-backend
EOF
