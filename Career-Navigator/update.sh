#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
STATE_DIR="/var/lib/career-navigator-showcase"
SERVICE="career-navigator-showcase.service"
BRANCH="main"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this script with sudo: sudo $0" >&2
  exit 1
fi

if ! id career-navigator >/dev/null 2>&1; then
  echo "The career-navigator service user is missing. Complete the initial deployment first." >&2
  exit 1
fi

mkdir -p "$STATE_DIR/backups"
REPO_DIR="$(git -C "$APP_DIR" rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$REPO_DIR" ]]; then
  echo "This deployment snapshot has no Git metadata. Push the updated source to the configured repository before using the online updater." >&2
  exit 1
fi

git -C "$REPO_DIR" fetch --prune origin "$BRANCH"
REMOTE_HEAD="$(git -C "$REPO_DIR" rev-parse "origin/$BRANCH")"
BASELINE_FILE="$APP_DIR/.deployment-upstream"
if [[ -f "$BASELINE_FILE" ]]; then
  BASELINE="$(cat "$BASELINE_FILE")"
else
  BASELINE="$(git -C "$REPO_DIR" rev-parse HEAD)"
fi
if [[ "$REMOTE_HEAD" == "$BASELINE" ]] && systemctl is-active --quiet "$SERVICE" && curl --fail --silent http://127.0.0.1:18732/ >/dev/null; then
  echo "Career Navigator is already up to date and healthy."
  exit 0
fi

systemctl stop "$SERVICE" 2>/dev/null || true
trap 'systemctl start "$SERVICE" >/dev/null 2>&1 || true' ERR

if [[ -f "$APP_DIR/database/store.json" ]]; then
  if [[ -f "$STATE_DIR/store.json" ]]; then
    cp -a "$STATE_DIR/store.json" "$STATE_DIR/backups/store-$(date -u +%Y%m%dT%H%M%SZ).json"
  fi
  cp -a "$APP_DIR/database/store.json" "$STATE_DIR/store.json"
fi

git -C "$REPO_DIR" clean -fd -e 'Career-Navigator/.env' -e 'Career-Navigator/venv' -e 'Career-Navigator/venv/**' -e 'Career-Navigator/update.sh' -e 'Career-Navigator/.deployment-upstream' -e 'Career-Navigator/database/uploads/'
git -C "$REPO_DIR" reset --hard "origin/$BRANCH"

if [[ ! -f "$STATE_DIR/store.json" ]]; then
  cp -a "$APP_DIR/database/store.json" "$STATE_DIR/store.json"
fi
cp -a "$STATE_DIR/store.json" "$APP_DIR/database/store.json"
chown career-navigator:career-navigator "$APP_DIR/database" "$APP_DIR/database/store.json"
chmod 660 "$APP_DIR/database/store.json"

if [[ ! -x "$APP_DIR/venv/bin/pip" ]]; then
  python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/pip" install --disable-pip-version-check -r "$APP_DIR/requirements.txt"
npm --prefix "$APP_DIR/frontend" ci --no-audit --no-fund
npm --prefix "$APP_DIR/frontend" run build

systemctl restart "$SERVICE"
systemctl --no-pager --full status "$SERVICE"
ready=false
for _ in {1..30}; do
  if curl --fail --silent http://127.0.0.1:18732/ >/dev/null; then
    ready=true
    break
  fi
  sleep 1
done
if [[ "$ready" != true ]]; then
  echo "Career Navigator did not become healthy after restart." >&2
  exit 1
fi
printf '%s\n' "$REMOTE_HEAD" > "$BASELINE_FILE"
trap - ERR
echo "Career Navigator updated successfully."
