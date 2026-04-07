#!/usr/bin/env bash
# APEX Platform — Frontend Startup Script

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
FRONTEND_DIR="$ROOT_DIR/frontend/dashboard"

CYAN='\033[0;36m'; GREEN='\033[0;32m'; RESET='\033[0m'

echo -e "${CYAN}Starting APEX Frontend Dashboard...${RESET}"

cd "$FRONTEND_DIR"

if [ ! -d "node_modules" ]; then
    echo "Installing dependencies..."
    npm ci
fi

export VITE_API_URL="${VITE_API_URL:-http://localhost:8000}"
export VITE_WS_URL="${VITE_WS_URL:-ws://localhost:8000}"

echo -e "${GREEN}Dashboard starting at http://localhost:3000${RESET}"
npm run dev -- --host 0.0.0.0 --port 3000
