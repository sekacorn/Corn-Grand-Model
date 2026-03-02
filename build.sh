#!/bin/bash
# Build script for Corn-Grand-Model (Linux/Mac/Git Bash)

set -euo pipefail

echo "========================================="
echo "Corn-Grand-Model Build Script"
echo "========================================="
echo ""

# Resolve Python command and check version.
echo "[1/4] Checking Python version..."
# Keep temp artifacts in a project-owned writable path.
PY_TEMP="$(pwd)/.tmp/pytemp"
mkdir -p "$PY_TEMP"
export TMPDIR="$PY_TEMP"
export TEMP="$PY_TEMP"
export TMP="$PY_TEMP"

# Try candidate Python launchers and keep the first one that returns a real version.
PYTHON_CMD=()
python_version=""

try_python_cmd() {
    local -a cmd=("$@")
    local version
    version=$("${cmd[@]}" --version 2>&1 | awk '{print $2}' || true)
    if [[ "$version" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]; then
        PYTHON_CMD=("${cmd[@]}")
        python_version="$version"
        return 0
    fi
    return 1
}

if command -v python3 >/dev/null 2>&1 && try_python_cmd python3; then
    :
elif command -v python >/dev/null 2>&1 && try_python_cmd python; then
    :
elif command -v py >/dev/null 2>&1 && try_python_cmd py -3.12; then
    :
elif command -v py >/dev/null 2>&1 && try_python_cmd py -3; then
    :
elif command -v py >/dev/null 2>&1 && try_python_cmd py; then
    :
else
    echo "Error: Python launcher not found or unusable (python3/python/py)."
    exit 1
fi

required_version="3.12"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "Error: Python $required_version or higher is required. Found: $python_version"
    exit 1
fi
echo "Python version: $python_version - OK"
echo ""

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "[2/4] Creating virtual environment..."
    "${PYTHON_CMD[@]}" -m venv venv
    echo "Virtual environment created."
else
    echo "[2/4] Virtual environment already exists."
fi
echo ""

# Resolve venv interpreter directly (works even when activation scripts are unavailable).
echo "[3/4] Resolving virtual environment interpreter..."
if [ -x "venv/bin/python" ]; then
    VENV_PYTHON="venv/bin/python"
elif [ -x "venv/Scripts/python.exe" ]; then
    VENV_PYTHON="venv/Scripts/python.exe"
else
    echo "Error: Could not find virtual environment python interpreter."
    exit 1
fi

# Ensure pip exists in the venv.
if ! "$VENV_PYTHON" -m pip --version >/dev/null 2>&1; then
    "$VENV_PYTHON" -m ensurepip --upgrade
fi

echo "Using interpreter: $VENV_PYTHON"
echo ""

# Install dependencies
echo "[4/4] Installing dependencies..."
# Use venv python -m pip to guarantee packages install into this project environment.
"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -e .
echo "Dependencies installed successfully."
echo ""

echo "========================================="
echo "Build completed successfully!"
echo "========================================="
echo ""
echo "Next steps:"
echo "  1. Copy .env.example to .env and configure"
echo "  2. Run: ./run_local.sh"
echo ""
