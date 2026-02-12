#!/usr/bin/env bash
set -euo pipefail

# Navigate to project root (parent directory of startup_scripts)
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Load .env
if [[ -f ".env" ]]; then
  export $(grep -v '^\s*#' .env | xargs) || true
else
  echo "ERROR: .env not found in project root"
  exit 1
fi

: "${CONDA_ENV:=personal_finance}"
: "${API_HOST:=127.0.0.1}"
: "${API_PORT:=8011}"
: "${WEB_PORT:=3011}"

echo "== Project: ${PROJECT_SLUG:-unknown} =="
echo "== Conda env: $CONDA_ENV =="
echo "== API: http://$API_HOST:$API_PORT =="

# Activate conda
if [[ -f "$HOME/opt/homebrew/anaconda3/etc/profile.d/conda.sh" ]]; then
  source "$HOME/opt/homebrew/anaconda3/etc/profile.d/conda.sh"
elif [[ -f "$HOME/anaconda3/etc/profile.d/conda.sh" ]]; then
  source "$HOME/anaconda3/etc/profile.d/conda.sh"
elif command -v conda >/dev/null 2>&1; then
  eval "$(conda shell.bash hook)"
else
  echo "ERROR: conda not found"
  exit 1
fi

conda activate "$CONDA_ENV"

mkdir -p data/logs .run

# Clean stale pidfiles if process is gone
cleanup_pidfile_if_dead() {
  local pidfile="$1"
  if [[ -f "$pidfile" ]]; then
    local pid
    pid="$(cat "$pidfile" || true)"
    if [[ -n "${pid:-}" ]] && ! kill -0 "$pid" 2>/dev/null; then
      rm -f "$pidfile"
    fi
  fi
}
cleanup_pidfile_if_dead ".run/api.pid"
cleanup_pidfile_if_dead ".run/web.pid"

# Start FastAPI only if present, and only if not already running via pidfile
API_PID=""
if python -c "import importlib; importlib.import_module('app.api.main')" >/dev/null 2>&1; then
  if [[ -f ".run/api.pid" ]] && kill -0 "$(cat .run/api.pid)" 2>/dev/null; then
    echo "FastAPI already running (PID $(cat .run/api.pid))."
    API_PID="$(cat .run/api.pid)"
  else
    echo "Starting FastAPI..."
    uvicorn app.api.main:app --host "$API_HOST" --port "$API_PORT" --reload \
      > data/logs/api.log 2>&1 &
    API_PID=$!
    echo "$API_PID" > .run/api.pid
  fi
else
  echo "FastAPI app not found at app/api/main.py yet; skipping API start."
fi

# Start frontend only if ./ui/personal-finance-ui exists, and only if not already running via pidfile
WEB_PID=""
if [[ -d "ui/personal-finance-ui" ]]; then
  echo "== WEB: http://$API_HOST:$WEB_PORT =="
  if [[ -f ".run/web.pid" ]] && kill -0 "$(cat .run/web.pid)" 2>/dev/null; then
    echo "Frontend already running (PID $(cat .run/web.pid))."
    WEB_PID="$(cat .run/web.pid)"
  else
    echo "Starting Frontend..."
    (
      cd ui/personal-finance-ui
      npm run dev -- --port "$WEB_PORT" > ../../data/logs/web.log 2>&1
    ) &
    WEB_PID=$!
    echo "$WEB_PID" > .run/web.pid
  fi
else
  echo "No ./ui/personal-finance-ui directory; skipping frontend."
fi

echo
echo "PID files:"
[[ -n "${API_PID:-}" ]] && echo "  API: .run/api.pid (PID $API_PID)" || true
[[ -n "${WEB_PID:-}" ]] && echo "  WEB: .run/web.pid (PID $WEB_PID)" || true
echo "Logs:"
echo "  API: data/logs/api.log"
echo "  WEB: data/logs/web.log"
echo
echo "Press Ctrl+C to stop processes started in THIS terminal, or run ./startup_scripts/stop_script.sh."

# Ctrl+C stops only the processes from this dev.sh run (best-effort)
cleanup() {
  echo "Stopping (Ctrl+C)..."
  if [[ -n "${API_PID:-}" ]] && kill -0 "$API_PID" 2>/dev/null; then
    kill "$API_PID" 2>/dev/null || true
  fi
  if [[ -n "${WEB_PID:-}" ]] && kill -0 "$WEB_PID" 2>/dev/null; then
    kill "$WEB_PID" 2>/dev/null || true
  fi
}
trap cleanup INT TERM

# Wait if started in this session
if [[ -n "${API_PID:-}" ]]; then
  wait "$API_PID" 2>/dev/null || true
fi
if [[ -n "${WEB_PID:-}" ]]; then
  wait "$WEB_PID" 2>/dev/null || true
fi
