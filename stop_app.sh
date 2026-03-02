#!/bin/bash
# Stop script for Corn-Grand-Model (Linux/Mac/Git Bash)

echo "========================================="
echo "Corn-Grand-Model - Stop Application"
echo "========================================="
echo ""

# Stop listener processes on the app ports first.
echo "[1/2] Stopping listeners on ports 8000 and 8501..."
STOPPED_ANY=0

if command -v lsof >/dev/null 2>&1; then
    for port in 8000 8501; do
        pids=$(lsof -ti :"$port" 2>/dev/null || true)
        if [ -n "$pids" ]; then
            echo "$pids" | xargs kill -9 2>/dev/null || true
            echo "Stopped listener(s) on port $port."
            STOPPED_ANY=1
        fi
    done
elif command -v fuser >/dev/null 2>&1; then
    fuser -k 8000/tcp 8501/tcp >/dev/null 2>&1 || true
    STOPPED_ANY=1
else
    echo "lsof/fuser not available; skipping direct port kill."
fi

# Also clean up common command patterns used by the app.
echo "[2/2] Stopping known app process patterns..."
pkill -f "uvicorn sem_osc.api:app" >/dev/null 2>&1 || true
pkill -f "streamlit run ui/streamlit_app.py" >/dev/null 2>&1 || true
pkill -f "corn-grand-model ui" >/dev/null 2>&1 || true
pkill -f "sem-osc ui" >/dev/null 2>&1 || true

if [ "$STOPPED_ANY" -eq 0 ]; then
    echo "No active app listeners were found."
fi

echo ""
echo "========================================="
echo "Application stopped successfully!"
echo "========================================="
