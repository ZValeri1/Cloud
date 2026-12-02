#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose up -d --build
docker compose ps
echo
echo "Готово: http://localhost:${NGINX_PORT:-8080}"
echo "Логи:   docker compose logs -f"
