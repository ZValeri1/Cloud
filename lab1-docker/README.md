# Лабораторная работа №1. Запуск приложения с использованием Docker

Дисциплина: «Разработка с использованием облачных платформ».

Цель — упаковать веб-сервис в Docker-образ, запустить его в контейнере, а затем поднять
несколько связанных контейнеров через Docker Compose. Это подготовка к запуску в Kubernetes.

| Задание | Где выполнено |
|---|---|
| 1. Interactive tutorial по Docker | [раздел 1](#1-interactive-tutorial-по-docker) |
| 2. Создать веб-сервис | `app/`, `wsgi.py` (Python + Flask) |
| 3. Dockerfile и запуск в Docker | `Dockerfile`, `scripts/docker-run.*` |
| 4. docker-compose.yaml, несколько контейнеров | `docker-compose.yaml`, `nginx/`, `scripts/compose-*.*` |

---

## Структура проекта

```
lab1-docker/
├── app/                      # исходный код веб-сервиса (Flask)
│   ├── __init__.py           # фабрика приложения, конфигурация из переменных окружения
│   ├── routes.py             # эндпоинты: /, /greeting, /api/info, /health
│   ├── counter.py            # счётчики: в памяти или в Redis
│   ├── templates/index.html  # HTML-страница
│   └── static/style.css
├── tests/test_app.py         # unit-тесты (pytest)
├── wsgi.py                   # точка входа (gunicorn wsgi:app / запуск из PyCharm)
├── requirements.txt          # зависимости: Flask, redis, gunicorn
├── requirements-dev.txt      # + pytest
├── Dockerfile                # сборка образа веб-сервиса
├── .dockerignore             # что не попадает в контекст сборки
├── docker-compose.yaml       # nginx + web + redis
├── nginx/nginx.conf          # балансировщик перед репликами web
└── scripts/                  # скрипты запуска (.ps1 — Windows, .sh — Linux/WSL)
    ├── docker-run.ps1 / .sh      # задание 3: build + run одного контейнера
    ├── compose-up.ps1 / .sh      # задание 4: docker compose up
    ├── compose-scale.ps1 / .sh   # масштабирование web до N реплик
    └── stop.ps1 / .sh            # остановить всё
```

---

## 1. Interactive tutorial по Docker

Пройдены материалы:
- https://training.play-with-docker.com/ — интерактивный туториал в браузере;
- https://selectel.ru/blog/courses/docker-from-scratch/ — курс «Docker с нуля»;
- Docker Desktop → Learning center → *welcome-to-docker*.

Основные команды, отработанные в туториале:

| Команда | Что делает |
|---|---|
| `docker run hello-world` | скачать образ и запустить контейнер |
| `docker run -d -p 8080:80 nginx` | запуск в фоне с пробросом порта хост:контейнер |
| `docker ps` / `docker ps -a` | запущенные / все контейнеры |
| `docker images` | список локальных образов |
| `docker logs -f <имя>` | логи контейнера |
| `docker exec -it <имя> sh` | зайти внутрь работающего контейнера |
| `docker stop` / `docker rm` / `docker rmi` | остановить / удалить контейнер / удалить образ |
| `docker build -t <имя>:<тег> .` | собрать образ из Dockerfile |
| `docker volume ls`, `docker network ls` | тома и сети |
| `docker compose up -d` / `down` | поднять / удалить группу сервисов |

---

## 2. Веб-сервис

Сервис написан на **Python 3.12 + Flask** (в ссылках к заданию — гайды Spring Boot на Java;
здесь реализованы те же сценарии средствами Python):

| Эндпоинт | Аналог из гайдов Spring | Ответ |
|---|---|---|
| `GET /?name=Иван` | *Serving Web Content* | HTML-страница «Hello, Иван!» + счётчик посещений и имя контейнера |
| `GET /greeting?name=Docker` | *Building a RESTful Web Service* | `{"id": 1, "content": "Hello, Docker!"}` |
| `GET /api/info` | — | hostname контейнера, версия, тип хранилища, счётчики |
| `GET /health` | Spring Actuator `/health` | `{"status": "UP", ...}` — используется в `HEALTHCHECK` |

Конфигурация — только через переменные окружения (принцип 12-factor app), поэтому
один и тот же образ работает и отдельно, и в compose:

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `REDIS_HOST` | не задана | если задана — счётчики в Redis, иначе в памяти |
| `REDIS_PORT` | `6379` | порт Redis |
| `APP_VERSION` | `1.0.0` | версия, отображается на странице |
| `GREETING_TEMPLATE` | `Hello, %s!` | шаблон приветствия |

Каждый ответ содержит заголовок `X-Served-By: <hostname контейнера>` — по нему видно,
какая реплика обработала запрос.

### Локальный запуск (без Docker, из PyCharm)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python wsgi.py          # http://localhost:8000
pytest                  # тесты
```

В PyCharm: открыть папку `lab1-docker` как проект → указать интерпретатор `.venv` →
запустить `wsgi.py` (Run).

---

## 3. Dockerfile и запуск в Docker

Ключевые решения в `Dockerfile`:

- базовый образ `python:3.12-slim` — официальный и компактный;
- `requirements.txt` копируется и устанавливается **до** копирования кода — слой с
  зависимостями кэшируется, и пересборка после правки кода занимает секунды;
- `.dockerignore` исключает `.venv`, `.git`, тесты и т.п. из контекста сборки;
- приложение запускается от непривилегированного пользователя `appuser`, а не от root;
- `HEALTHCHECK` раз в 15 с опрашивает `/health` — статус виден в `docker ps` (`healthy`);
- в продакшене работает `gunicorn`, а не встроенный dev-сервер Flask.

### Запуск скриптом

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File scripts\docker-run.ps1
```
```bash
# Linux / WSL
bash scripts/docker-run.sh
```

### То же самое вручную

```bash
docker build -t lab1-web:1.0 .
docker run -d --name lab1-web -p 8000:8000 lab1-web:1.0
docker ps                      # STATUS: Up ... (healthy)
curl http://localhost:8000/greeting?name=Docker
docker logs -f lab1-web
docker stop lab1-web && docker rm lab1-web
```

Открыть http://localhost:8000. В этом режиме Redis нет, поэтому `storage = memory`:
после пересоздания контейнера счётчик обнулится.

---

## 4. Docker Compose: несколько контейнеров

```
              :8080
 браузер ──────────► nginx ──round-robin──► web (реплика 1) ─┐
                                        ├─► web (реплика 2) ─┼──► redis (volume redis-data)
                                        └─► web (реплика 3) ─┘
```

`docker-compose.yaml` описывает три сервиса в общей сети `backend`:

| Сервис | Образ | Роль |
|---|---|---|
| `nginx` | `nginx:1.27-alpine` | единственная точка входа (порт 8080), балансирует запросы между репликами `web` |
| `web` | собирается из `Dockerfile` | веб-сервис; наружу порт не публикуется (`expose`) |
| `redis` | `redis:7-alpine` | общее хранилище счётчиков; данные в именованном томе `redis-data` |

Что показывает compose-файл:
- **сервисное обнаружение**: контейнеры обращаются друг к другу по именам сервисов
  (`REDIS_HOST: redis`, `proxy_pass http://web_backend` → `web:8000`) через встроенный DNS Docker;
- **порядок запуска по готовности**: `depends_on` с `condition: service_healthy` —
  `web` ждёт, пока Redis ответит на `PING`, а `nginx` ждёт healthy-статуса `web`;
- **хранение данных**: том `redis-data` — счётчик переживает `docker compose down`/`up`;
- **перезапуск при падении**: `restart: unless-stopped`;
- **масштабирование**: `--scale web=N`.

### Запуск

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File scripts\compose-up.ps1
```
```bash
# Linux / WSL
bash scripts/compose-up.sh
```

Вручную: `docker compose up -d --build`, затем `docker compose ps`.
Открыть http://localhost:8080 (другой порт: `NGINX_PORT=9090 docker compose up -d`).

### Масштабирование и балансировка

```powershell
powershell -ExecutionPolicy Bypass -File scripts\compose-scale.ps1 -Replicas 3
```
```bash
bash scripts/compose-scale.sh 3
```

Скрипт поднимает 3 реплики `web`, перезапускает nginx (он резолвит имя `web` при старте)
и делает 6 запросов к `/greeting`: имя контейнера (заголовок `X-Served-By`) меняется по кругу,
а `id` растёт подряд — 1, 2, 3… — потому что счётчик общий для всех реплик и хранится в Redis.
То же видно в браузере: обновляй страницу http://localhost:8080 — поле «Контейнер» меняется,
а «Посещений» растёт на 1 при каждом обновлении.

### Полезные команды

```bash
docker compose ps                    # состояние сервисов
docker compose logs -f web           # логи всех реплик web
docker compose exec redis redis-cli get visits   # заглянуть в Redis
docker compose stop redis            # «уронить» Redis -> /greeting вернёт 503, /health покажет storage_status DOWN
docker compose start redis
docker compose down                  # удалить контейнеры и сеть (том сохранится)
docker compose down -v               # + удалить том с данными
```

Остановить всё: `scripts\stop.ps1` (с `-Volumes` — вместе с данными) или `bash scripts/stop.sh [-v]`.

---

## Требования

- Docker Desktop (Windows) или Docker Engine + плагин Compose v2 (`docker compose version`);
- свободные порты 8000 и 8080;
- для локального запуска без Docker — Python 3.10+.
