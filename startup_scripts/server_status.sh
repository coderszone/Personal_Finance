#!/usr/bin/env bash
set -euo pipefail

# Navigate to project root (parent directory of startup_scripts)
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Load .env
if [[ -f ".env" ]]; then
  export $(grep -v '^\s*#' .env | xargs) || true
fi

: "${API_HOST:=127.0.0.1}"
: "${API_PORT:=8011}"
: "${WEB_PORT:=3011}"

check_pidfile() {
  local name="$1"
  local pidfile="$2"
  local url="$3"

  if [[ ! -f "$pidfile" ]]; then
    echo "$name: STOPPED (no pidfile)"
    return
  fi

  local pid
  pid="$(cat "$pidfile" || true)"

  if [[ -z "${pid:-}" ]]; then
    echo "$name: STOPPED (empty pidfile)"
    return
  fi

  if kill -0 "$pid" 2>/dev/null; then
    echo "$name: RUNNING (PID $pid) → $url"
  else
    echo "$name: STOPPED (stale pidfile, PID $pid)"
  fi
}

echo "== Project: ${PROJECT_SLUG:-unknown} =="
echo

check_pidfile "API" ".run/api.pid" "http://${API_HOST}:${API_PORT}"
check_pidfile "WEB" ".run/web.pid" "http://${API_HOST}:${WEB_PORT}"

echo
