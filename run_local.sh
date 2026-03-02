#!/bin/bash
# Local run script for Corn-Grand-Model (Linux/Mac/Git Bash)

set -e

echo "========================================="
echo "Corn-Grand-Model - Local Run"
echo "========================================="
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Error: Virtual environment not found."
    echo "Please run ./build.sh first."
    exit 1
fi

# Resolve virtual environment executables directly (works in Git Bash on Windows).
echo "[1/5] Resolving virtual environment executables..."
if [ -x "venv/bin/python" ]; then
    VENV_PYTHON="venv/bin/python"
    if [ -x "venv/bin/corn-grand-model" ]; then
        CLI_CMD="venv/bin/corn-grand-model"
    elif [ -x "venv/bin/sem-osc" ]; then
        CLI_CMD="venv/bin/sem-osc"
    else
        CLI_CMD="$VENV_PYTHON -m sem_osc.cli"
    fi
elif [ -x "venv/Scripts/python.exe" ]; then
    VENV_PYTHON="venv/Scripts/python.exe"
    if [ -x "venv/Scripts/corn-grand-model.exe" ]; then
        CLI_CMD="venv/Scripts/corn-grand-model.exe"
    elif [ -x "venv/Scripts/sem-osc.exe" ]; then
        CLI_CMD="venv/Scripts/sem-osc.exe"
    else
        CLI_CMD="$VENV_PYTHON -m sem_osc.cli"
    fi
else
    echo "Error: Could not find virtual environment python interpreter."
    exit 1
fi
echo "Using CLI command: $CLI_CMD"
echo ""

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "[2/5] Creating .env from .env.example..."
    cp .env.example .env
    echo "Please edit .env file with your configuration."
else
    echo "[2/5] .env file found."
fi
echo ""

# Create data directory if it doesn't exist
echo "[3/5] Checking data directory..."
mkdir -p data
echo "Data directory ready."
echo ""

# Initialize database if it doesn't exist
if [ ! -f "data/patterns.duckdb" ]; then
    echo "[4/5] Initializing database..."
    eval "$CLI_CMD init-db"
    echo "Database initialized."
else
    echo "[4/5] Database already exists."
fi
echo ""

# Start local API + UI
echo "[5/5] Starting API and Streamlit UI..."
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
API_HOST="${API_HOST:-127.0.0.1}"
API_PORT="${API_PORT:-8000}"
UI_HOST="${UI_HOST:-127.0.0.1}"
UI_PORT="${UI_PORT:-8501}"

API_PID=""

cleanup() {
    if [ -n "$API_PID" ] && kill -0 "$API_PID" >/dev/null 2>&1; then
        kill "$API_PID" >/dev/null 2>&1 || true
    fi
}

trap cleanup INT TERM EXIT

if command -v curl >/dev/null 2>&1 && curl -sS --max-time 2 "http://$API_HOST:$API_PORT/health" >/dev/null 2>&1; then
    echo "API already running at http://$API_HOST:$API_PORT. Reusing existing process."
else
    echo "Starting API at http://$API_HOST:$API_PORT ..."
    mkdir -p .tmp
    "$VENV_PYTHON" -m uvicorn sem_osc.api:app --host "$API_HOST" --port "$API_PORT" > .tmp/api_local.out.log 2> .tmp/api_local.err.log &
    API_PID=$!
    sleep 2
    if ! kill -0 "$API_PID" >/dev/null 2>&1; then
        echo "Error: API failed to start. See .tmp/api_local.err.log"
        exit 1
    fi
fi

echo ""
echo "========================================="
echo "Application starting..."
echo "UI:  http://$UI_HOST:$UI_PORT"
echo "API: http://$API_HOST:$API_PORT/docs"
echo "Press Ctrl+C to stop"
echo "========================================="
echo ""

"$VENV_PYTHON" -m streamlit run ui/streamlit_app.py \
  --server.address "$UI_HOST" \
  --server.port "$UI_PORT" \
  --server.headless true \
  --browser.gatherUsageStats false
