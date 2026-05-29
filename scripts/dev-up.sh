#!/usr/bin/env bash
# Build and start the local Docker dev stack, then restart the nginx gateway
# so upstream IPs are refreshed after backend/frontend/line-bot recreate.
#
# Usage (from anywhere):
#   ./scripts/dev-up.sh

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="${REPO_ROOT}/infra/dev/docker-compose.yml"

cd "${REPO_ROOT}"

echo "Building and starting dev stack..."
docker compose -f "${COMPOSE_FILE}" up -d --build

echo "Restarting gateway (refresh nginx upstream DNS)..."
docker compose -f "${COMPOSE_FILE}" restart gateway
