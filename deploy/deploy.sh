#!/usr/bin/env bash
#
# Deploy or update the Discord ticket bot on a Linux VPS (systemd).
# Run as root (or with sudo) from the cloned repo:
#     sudo bash deploy/deploy.sh
#
set -euo pipefail

SERVICE_NAME="ticket-bot"

# Repo root = parent of this script's directory.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PY_BIN="$(command -v python3 || true)"

echo "[deploy] Repo: $REPO_DIR"

if [ -z "$PY_BIN" ]; then
  echo "[deploy] python3 not found. Install it first: apt install python3 python3-venv" >&2
  exit 1
fi

# 1. Virtual environment + dependencies
if [ ! -d "$REPO_DIR/venv" ]; then
  echo "[deploy] Creating virtualenv..."
  "$PY_BIN" -m venv "$REPO_DIR/venv"
fi
echo "[deploy] Installing dependencies..."
"$REPO_DIR/venv/bin/pip" install --upgrade pip >/dev/null
"$REPO_DIR/venv/bin/pip" install -r "$REPO_DIR/requirements.txt"

# 2. Config files (first run only)
if [ ! -f "$REPO_DIR/config.json" ]; then
  cp "$REPO_DIR/config.example.json" "$REPO_DIR/config.json"
  echo "[deploy] Created config.json from example - EDIT IT with your channel/role IDs."
fi
if [ ! -f "$REPO_DIR/.env" ]; then
  cp "$REPO_DIR/.env.example" "$REPO_DIR/.env"
  chmod 600 "$REPO_DIR/.env"
  echo "[deploy] Created .env from example - EDIT IT with your token and guild ID."
fi

# 3. systemd unit (generated with the real paths)
UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
echo "[deploy] Writing $UNIT_PATH"
cat > "$UNIT_PATH" <<EOF
[Unit]
Description=Discord Ticket Bot (Components v2)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$REPO_DIR
EnvironmentFile=$REPO_DIR/.env
ExecStart=$REPO_DIR/venv/bin/python ticket_bot.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "$SERVICE_NAME" >/dev/null 2>&1 || true

echo
echo "[deploy] Done. Next steps:"
echo "  1. Edit $REPO_DIR/.env         (DISCORD_TOKEN, DISCORD_GUILD_ID)"
echo "  2. Edit $REPO_DIR/config.json  (channel IDs, role IDs, categories)"
echo "  3. sudo systemctl restart $SERVICE_NAME"
echo "  4. journalctl -u $SERVICE_NAME -f   # watch logs"
