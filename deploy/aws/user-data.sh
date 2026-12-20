#!/bin/bash
# EC2 user-data (cloud-init) for Ubuntu 24.04 LTS.
# Installs Docker Engine + Compose plugin + Ansible, clones the repo and starts
# the stack. Paste it into "Advanced details -> User data" when launching.
set -euxo pipefail
exec > >(tee /var/log/asteroid-bootstrap.log) 2>&1

REPO_URL="https://github.com/adin005/Asteroid-Classification.git"
APP_USER="ubuntu"
APP_DIR="/home/${APP_USER}/Asteroid-Classification"

# --- Docker Engine + Compose plugin (official apt repository) ---
apt-get update
apt-get install -y ca-certificates curl git gnupg
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
usermod -aG docker "${APP_USER}"
systemctl enable --now docker

# --- Ansible control node on the Docker host ---
apt-get install -y pipx
sudo -u "${APP_USER}" pipx install --include-deps ansible-core
sudo -u "${APP_USER}" /home/${APP_USER}/.local/bin/ansible-galaxy collection install community.docker

# --- small swap file: t3.micro/small builds Angular more reliably ---
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# --- application ---
sudo -u "${APP_USER}" git clone "${REPO_URL}" "${APP_DIR}"
cd "${APP_DIR}"
TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
PUBLIC_IP=$(curl -s -H "X-aws-ec2-metadata-token: ${TOKEN}" http://169.254.169.254/latest/meta-data/public-ipv4)
sudo -u "${APP_USER}" cp .env.example .env
sed -i "s|^CORS_ALLOWED_ORIGINS=.*|CORS_ALLOWED_ORIGINS=http://${PUBLIC_IP},http://localhost|" .env
docker compose up -d --build
docker compose ps
