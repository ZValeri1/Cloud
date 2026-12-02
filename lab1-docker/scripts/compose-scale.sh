#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

N="${1:-3}"
PORT="${NGINX_PORT:-8080}"

docker compose up -d --scale web="$N"
docker compose restart nginx
docker compose ps
echo
echo ">>> 6 запросов к /greeting: контейнер меняется по кругу, а id растёт подряд (счётчик общий, в Redis):"
sleep 2
for i in $(seq 1 6); do
  resp=$(curl -s -i "http://localhost:$PORT/greeting?name=Docker")
  host=$(printf '%s\n' "$resp" | grep -i '^X-Served-By:' | awk '{print $2}' | tr -d '\r')
  body=$(printf '%s\n' "$resp" | tail -n 1)
  echo "$i  контейнер=$host  $body"
done
