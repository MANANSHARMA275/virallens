#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 EC2 server for the ViralLens backend.
# Run on the server as the default "ubuntu" user:   bash deploy/setup.sh
# It installs Docker, adds swap, opens the firewall for SSH/HTTP/HTTPS only, and creates .env.
# It does NOT start anything that costs money elsewhere and needs no AWS keys.
set -euo pipefail

echo "==> 1/4 Docker Engine + Compose plugin (official Docker repository)"
if ! command -v docker >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y ca-certificates curl
  sudo install -m 0755 -d /etc/apt/keyrings
  sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" |
    sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  sudo usermod -aG docker "$USER"
fi

echo "==> 2/4 Swap (a safety net: the worker briefly needs extra memory while models load)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo "/swapfile none swap sw 0 0" | sudo tee -a /etc/fstab >/dev/null
fi

echo "==> 3/4 Firewall: only SSH, HTTP and HTTPS (the AWS security group should match)"
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

echo "==> 4/4 .env with a random database password"
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" .env
  echo "Created .env. Now edit it: API_DOMAIN, WEB_ORIGINS (your Vercel URL), LLM settings."
  grep -q '^API_DOMAIN=' .env || echo "API_DOMAIN=api.example.com" >> .env
fi

echo
echo "Done. Log out and back in (so the docker group applies), copy models/serving to this server, then:"
echo "  docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d --build api worker caddy"
