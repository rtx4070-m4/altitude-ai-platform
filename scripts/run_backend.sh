#!/usr/bin/env bash
# APEX Platform — Backend Services Startup Script

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

RED='\033[0;31m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'; RESET='\033[0m'

echo -e "${CYAN}╔══════════════════════════════════════╗"
echo -e "║  APEX Backend Services Launcher     ║"
echo -e "╚══════════════════════════════════════╝${RESET}"

# Load env
[ -f "$ROOT_DIR/.env" ] && source "$ROOT_DIR/.env" || echo -e "${RED}Warning: .env not found${RESET}"

MODE="${1:-docker}"  # docker | local

if [ "$MODE" = "docker" ]; then
    echo -e "\n${GREEN}Starting all services with Docker Compose...${RESET}"
    cd "$ROOT_DIR"
    docker-compose up -d postgres redis influxdb
    echo "Waiting for database..."
    sleep 5
    docker-compose up -d rust-gateway java-api php-cms ml-api
    echo -e "\n${GREEN}Services starting:${RESET}"
    echo "  Gateway:  http://localhost:8000"
    echo "  Java API: http://localhost:8080"
    echo "  ML API:   http://localhost:8001"
    echo "  PHP CMS:  http://localhost:8082"
    docker-compose logs -f
else
    echo -e "\n${GREEN}Starting services locally...${RESET}"
    # Rust gateway
    cd "$ROOT_DIR/backend/rust-gateway" && cargo build --release
    ./target/release/apex-gateway &
    RUST_PID=$!
    echo "Rust gateway PID: $RUST_PID"

    # ML API
    cd "$ROOT_DIR/ml/python"
    uvicorn api.main:app --host 0.0.0.0 --port 8001 --reload &
    ML_PID=$!
    echo "ML API PID: $ML_PID"

    echo -e "\n${GREEN}Services running. Ctrl+C to stop all.${RESET}"
    trap "kill $RUST_PID $ML_PID 2>/dev/null; echo 'Services stopped.'" INT TERM
    wait
fi
