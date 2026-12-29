#!/usr/bin/env bash
# BeatAnalyzer Linux/macOS Installation & Runner
set -e

echo "======================================================================"
echo "         BeatAnalyzer - CPJKU beat_this Setup (Linux / macOS)"
echo "======================================================================"

if ! command -v python3 &> /dev/null; then
    echo "[ERROR] python3 not found. Please install Python 3.13 (3.10 to 3.13 are tested)."
    exit 1
fi

# activate is written last: without it an earlier try stopped half way (Debian without python3-venv)
if [ ! -f "venv/bin/activate" ]; then
    python3 backend/python_check.py || [ $? -eq 2 ] || exit 1
    echo "[1/4] Creating the Python environment in venv/ ..."
    python3 -m venv venv
fi

PY=venv/bin/python   # called directly: activate holds the old path when the folder was moved

echo "[2/4] Updating pip..."
$PY -m pip install --upgrade pip

echo "[3/4] Installing dependencies..."
$PY -m pip install -r requirements.txt

if [ ! -f "dist/index.html" ] && command -v npm &> /dev/null; then
    echo "[4/4] Building the frontend..."
    npm install
    npm run build
fi

$PY backend/resolve_plugin.py auto || true

echo "======================================================================"
echo " Starting the server on http://localhost:8000 ..."
echo "======================================================================"

# the server opens the browser as soon as it is ready
$PY backend/server.py --open-browser
