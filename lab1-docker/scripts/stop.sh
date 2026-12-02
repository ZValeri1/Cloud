#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

docker rm -f lab1-web >/dev/null 2>&1 || true
docker compose down "$@"
