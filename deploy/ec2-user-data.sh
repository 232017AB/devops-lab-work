#!/bin/bash
# AWS EC2 bootstrap (paste into "User data" when launching an Ubuntu 24.04 instance).
# Installs Docker + Compose, clones the repo, points CORS at the public IP,
# builds the three images and starts the stack. Progress log: /var/log/early-warning-deploy.log
set -euxo pipefail
exec > >(tee -a /var/log/early-warning-deploy.log) 2>&1

REPO_URL="https://github.com/232017AB/devops-lab-work.git"
BRANCH="main"
APP_DIR="/opt/devops-lab-work"

# 1. Swap: small instances (1-2 GB RAM) run out of memory building XGBoost/Angular
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# 2. Docker Engine + Compose plugin (official convenience script)
apt-get update -y
apt-get install -y git curl ca-certificates
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker
usermod -aG docker ubuntu || true

# 3. Code
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" fetch origin "$BRANCH" && git -C "$APP_DIR" checkout "$BRANCH" && git -C "$APP_DIR" pull --ff-only
else
  git clone --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
fi
chown -R ubuntu:ubuntu "$APP_DIR"
cd "$APP_DIR"

# 4. Allow the browser origin http://<public-ip>:4200 (IMDSv2)
TOKEN=$(curl -sX PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
PUBLIC_IP=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
cat > .env <<ENV
CORS_ORIGINS=http://${PUBLIC_IP}:4200,http://localhost:4200,http://127.0.0.1:4200
ENV

# 5. Build + run
docker compose build
docker compose up -d --wait --wait-timeout 300
docker compose ps
echo "DEPLOYED: http://${PUBLIC_IP}:4200  (PHP API http://${PUBLIC_IP}:8080, Flask http://${PUBLIC_IP}:5000)"
