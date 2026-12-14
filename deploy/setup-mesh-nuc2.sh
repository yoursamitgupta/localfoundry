#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

echo "[1/3] Setting up Python virtual environment..."
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip >/dev/null
pip install -e . >/dev/null

echo "[2/3] Installing user systemd daemon (edge-llm-forge.service)..."
mkdir -p "$HOME/.config/systemd/user"
sed "s|__APP_DIR__|$APP_DIR|g" deploy/edge-llm-forge.service > "$HOME/.config/systemd/user/edge-llm-forge.service"

systemctl --user daemon-reload
systemctl --user enable --now edge-llm-forge.service
systemctl --user restart edge-llm-forge.service

echo "[3/3] Checking service status..."
sleep 2
systemctl --user is-active edge-llm-forge.service
curl -sS http://127.0.0.1:8090/v1/models
echo ""
