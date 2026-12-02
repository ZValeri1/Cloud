#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

IMAGE="lab1-web:1.0"
NAME="lab1-web"
PORT="${PORT:-8000}"

echo ">>> docker build -t $IMAGE ."
docker build -t "$IMAGE" .

echo ">>> удаляем старый контейнер $NAME (если был)"
docker rm -f "$NAME" >/dev/null 2>&1 || true

echo ">>> docker run -d --name $NAME -p $PORT:8000 $IMAGE"
docker run -d --name "$NAME" -p "$PORT:8000" -e APP_VERSION=1.0.0 "$IMAGE"

docker ps --filter "name=$NAME"
echo
echo "Готово: http://localhost:$PORT  |  API: http://localhost:$PORT/greeting?name=Docker"
echo "Логи:   docker logs -f $NAME"
