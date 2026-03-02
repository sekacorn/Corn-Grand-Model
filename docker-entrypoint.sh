#!/usr/bin/env bash
set -euo pipefail

API_HOST="${API_HOST:-0.0.0.0}"
API_PORT="${API_PORT:-8000}"
UI_HOST="${UI_HOST:-0.0.0.0}"
UI_PORT="${UI_PORT:-8501}"

mkdir -p /app/data /app/data/reports /app/exports

term_handler() {
  if [[ -n "${api_pid:-}" ]] && kill -0 "$api_pid" 2>/dev/null; then
    kill "$api_pid"
  fi
  if [[ -n "${ui_pid:-}" ]] && kill -0 "$ui_pid" 2>/dev/null; then
    kill "$ui_pid"
  fi
}

trap term_handler SIGTERM SIGINT

uvicorn sem_osc.api:app --host "$API_HOST" --port "$API_PORT" &
api_pid=$!

python -m streamlit run ui/streamlit_app.py \
  --server.address "$UI_HOST" \
  --server.port "$UI_PORT" \
  --server.headless true \
  --server.enableCORS false \
  --server.enableXsrfProtection false &
ui_pid=$!

wait -n "$api_pid" "$ui_pid"
status=$?
term_handler
wait
exit "$status"
