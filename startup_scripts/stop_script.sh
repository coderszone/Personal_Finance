#!/usr/bin/env bash
set -euo pipefail

# Navigate to project root (parent directory of startup_scripts)
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

stop_from_pidfile() {
  local name="$1"
  local pidfile="$2"

  if [[ ! -f "$pidfile" ]]; then
    echo "$name: no pidfile ($pidfile)"
    return
  fi

  local pid
  pid="$(cat "$pidfile" || true)"

  if [[ -z "${pid:-}" ]]; then
    echo "$name: empty pidfile ($pidfile)"
    rm -f "$pidfile"
    return
  fi

  if kill -0 "$pid" 2>/dev/null; then
    echo "Stopping $name (PID $pid)..."
    kill "$pid" 2>/dev/null || true
  else
    echo "$name: process not running (stale PID $pid)"
  fi

  rm -f "$pidfile"
}

stop_from_pidfile "API" ".run/api.pid"
stop_from_pidfile "WEB" ".run/web.pid"

echo "Done."
