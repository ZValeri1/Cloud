# Лабораторная работа №2. Веб-приложение с использованием протокола S3

Дисциплина: «Разработка с использованием облачных платформ».

**S3 Gallery** — веб-приложение для работы с бакетами и объектами по протоколу S3. Облачный режим настроен для Yandex Object Storage. Для локальной проверки используется SeaweedFS.

## 1. Локальный запуск с Docker

1. Запустите Docker Desktop. Для этого сценария нужен Docker Compose 2.24 или новее. Локальный SeaweedFS запускается вместе с приложением. Файл `.env` и облачные ключи не требуются.
2. Откройте PowerShell и скачайте репозиторий. Если репозиторий уже скачан, сразу перейдите в его папку `lab2-s3`.

   ```powershell
   git clone https://github.com/ZValeri1/Cloud.git
   cd Cloud/lab2-s3
   ```

3. Из папки `lab2-s3` соберите и запустите оба контейнера.

   ```powershell
   docker compose -p lab2-s3-local -f docker-compose.yaml -f compose.local.yaml up -d --build --wait
   ```

4. Откройте [S3 Gallery](http://localhost:8000/). Создайте тестовый бакет, загрузите файл и откройте его из списка объектов. Для проверки через HTTP выполните команды ниже. `/health` вернёт статус `UP`, а `/api/buckets` покажет список бакетов. На новом стенде он пуст.

   ```powershell
   curl.exe -fsS http://localhost:8000/health
   curl.exe -fsS http://localhost:8000/api/buckets
   ```

5. Чтобы остановить стенд, выполните команду ниже. Бакеты и объекты сохранятся в томе `s3-data` и будут доступны после следующего запуска.

   ```powershell
   docker compose -p lab2-s3-local -f docker-compose.yaml -f compose.local.yaml down
   ```

Если порты заняты, перед запуском можно задать `$env:APP_PORT = '18000'` и `$env:S3_LOCAL_PORT = '19001'` в PowerShell. В таком случае веб-интерфейс и HTTP-проверки будут доступны на порту 18000. Для запуска с реальным облачным хранилищем используйте разделы 2 и 3.

## Возможности приложения

| Требование задания | Как реализовано |
|---|---|
| Создавать бакеты | форма «Создать бакет» на главной, `POST /api/buckets` |
| Удалять бакеты | кнопка «Удалить» (с опцией «вместе с содержимым»), `DELETE /api/buckets/<bucket>` |
| Просматривать список бакетов | главная страница, `GET /api/buckets` |
| Создавать данные в бакете | загрузка файлов с подписью, запись «ключ → значение», папки; `PUT /api/buckets/<bucket>/object?key=...` |
| Удалять данные | кнопка «×» на плитке / «Удалить» на странице объекта, удаление папки целиком; `DELETE /api/buckets/<bucket>/object?key=...` |
| Просматривать данные | галерея с превью, страница объекта (картинка/текст/видео/аудио, метаданные, скачивание); `GET /api/buckets/<bucket>/objects`, `GET .../object?key=...` |

## Технологии

- **Python 3.12 + Flask** — веб-приложение, страницы на шаблонах Jinja2 (HTML + CSS, без JS-фреймворков).
- **boto3** — официальный AWS SDK для Python. Работает с любым S3-совместимым хранилищем:
  достаточно указать `endpoint_url` провайдера (аналог Java SDK из задания).
- **Yandex Object Storage** — облачное S3-хранилище для бакетов и файлов.
- **gunicorn + Docker** — запуск в контейнере (по аналогии с лабораторной №1).

## Структура проекта

```
lab2-s3/
├── app/
│   ├── __init__.py          фабрика приложения, конфигурация из переменных окружения, обработка ошибок
│   ├── storage.py           слой работы с S3 через boto3: бакеты, объекты, папки, метаданные, presigned URL
│   ├── web.py               веб-интерфейс (HTML-страницы и формы)
│   ├── api.py               JSON API (те же операции для curl/Postman)
│   ├── templates/           base.html, index.html (бакеты), bucket.html (галерея), object.html (объект)
│   └── static/style.css
├── tests/
│   ├── fake_s3.py           поддельный S3-клиент в памяти для тестов без облака
│   └── test_app.py          тесты pytest
├── wsgi.py                  точка входа: загружает .env и создаёт приложение
├── requirements.txt         Flask, boto3, python-dotenv, gunicorn
├── requirements-dev.txt     + pytest
├── .env.example             шаблон настроек подключения (скопировать в .env)
├── Dockerfile
├── docker-compose.yaml      запуск приложения с облачным хранилищем
└── compose.local.yaml       локальное хранилище SeaweedFS для проверки
```

## 2. Создание ресурса в облаке

1. Войдите в консоль Yandex Cloud, выберите учебный каталог и создайте в нём сервисный аккаунт, например `lab2-s3`. [Консоль](https://console.yandex.cloud/) · [Создание сервисного аккаунта](https://yandex.cloud/ru/docs/iam/operations/sa/create)
2. Назначьте этому аккаунту роль `storage.editor` **на каталог**. Она даёт приложению права создавать, просматривать и удалять приватные бакеты и их объекты. [Роли Object Storage](https://yandex.cloud/ru/docs/storage/security/)
3. На странице сервисного аккаунта выберите **Создать новый ключ → Создать статический ключ доступа** и сохраните идентификатор и секретный ключ. Первый приватный бакет можно создать через приложение после подключения. [Создание статического ключа](https://yandex.cloud/ru/docs/iam/operations/authentication/manage-access-keys)

## 3. Настройка и запуск с облачным S3

Из папки `lab2-s3` откройте файл настроек. Если `.env` уже существует, команда сохранит его.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Укажите параметры Yandex Object Storage и замените заглушки на статические ключи сервисного аккаунта. Если в `.env` указан адрес другого провайдера, замените также адрес и регион.

```
S3_ENDPOINT_URL=https://storage.yandexcloud.net
S3_REGION=ru-central1
S3_ACCESS_KEY_ID=<идентификатор статического ключа>
S3_SECRET_ACCESS_KEY=<секретный ключ>
S3_ADDRESSING_STYLE=path
S3_BUCKET_LOCATION=
MAX_UPLOAD_MB=50
SECRET_KEY=<любая случайная строка>
```

Файл `.env` содержит секреты и **не попадает в git** (указан в `.gitignore`) и в Docker-образ
(указан в `.dockerignore`). В репозиторий коммитится только шаблон `.env.example`.

| Переменная | Назначение |
|---|---|
| `S3_ENDPOINT_URL` | адрес S3 API провайдера |
| `S3_REGION` | регион (участвует в подписи запросов AWS Signature V4) |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | ключи доступа |
| `S3_ADDRESSING_STYLE` | `path` — `endpoint/bucket/key`, `virtual` — `bucket.endpoint/key` |
| `S3_BUCKET_LOCATION` | необязательный `LocationConstraint` при создании бакетов. Для Yandex Object Storage оставьте пустым |
| `S3_PUBLIC_ENDPOINT_URL` | адрес, который видит браузер при открытии временной ссылки. По умолчанию используется `S3_ENDPOINT_URL` |
| `MAX_UPLOAD_MB` | максимальный размер загружаемого файла |
| `SECRET_KEY` | ключ Flask для подписи cookie (всплывающие сообщения) |

### Из PyCharm (локально)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python wsgi.py            # http://localhost:8000
pytest                    # тесты, облако не нужно
```

### В Docker

Если на порту 8000 работает локальный стенд, остановите его первой командой. Для облачного режима запустите основной файл Compose.

```powershell
docker compose -p lab2-s3-local -f docker-compose.yaml -f compose.local.yaml stop
docker compose up -d --build --wait
curl.exe -fsS http://localhost:8000/api/buckets
```

Ключи передаются в контейнер из `.env` через `env_file` в `docker-compose.yaml`.
Успешный `GET /api/buckets` проверяет доступ к S3. Пустой массив `[]` означает, что сервисному аккаунту пока не видны бакеты. Откройте [S3 Gallery](http://localhost:8000/), создайте приватный бакет с уникальным именем и загрузите файл. Проверьте появление бакета и файла в разделе **Object Storage** консоли Yandex Cloud. Бакеты локального стенда остаются в SeaweedFS.

Для повторного запуска в Docker Desktop откройте **Containers** и нажмите **▶** у проекта `lab2-s3`. После изменения `.env` пересоздайте контейнер из папки проекта командой `docker compose up -d --force-recreate --wait`, чтобы он получил новые настройки.

## 4. Последовательность проверки для сдачи

1. Создайте через главную страницу бакет с уникальным именем, например `lab2-s3-<ваш-суффикс>`. Вернитесь на главную и убедитесь, что бакет появился в списке.
2. Откройте бакет, добавьте запись `notes/hello.txt` со значением `Привет, S3!` и загрузите изображение с подписью. Откройте оба объекта. Проверьте текст, превью фотографии, размер и скачивание.
3. Перезапустите контейнер `web` той же командой Compose с подкомандой `restart web`. После перезапуска откройте бакет и убедитесь, что оба объекта сохранились. В облачном режиме найдите их также в консоли провайдера.
4. Попробуйте удалить непустой бакет через API или кнопку на главной. API вернёт HTTP 409, а интерфейс сообщит, что бакет не пуст. Удалите оба объекта по отдельности и убедитесь по списку, что бакет пуст. Если удаление оставило маркер папки, удалите и его.
5. Удалите опустевший бакет. Проверьте, что он исчез из списка приложения и, при облачной проверке, из консоли провайдера.

## 5. Как это работает

- **Локальный S3.** Flask обращается к SeaweedFS по адресу `http://s3:8333` внутри сети Docker. Временные ссылки для браузера по умолчанию используют `http://localhost:19000`. [Режим mini в SeaweedFS](https://github.com/seaweedfs/seaweedfs#quick-start)
- **Бакет** — контейнер верхнего уровня; имя уникально для всех пользователей хранилища.
- **Объект** — данные + метаданные, адресуются **ключом** (`trip/sunset.png`). По сути S3 —
  key-value хранилище: `PUT key` сохраняет значение, `GET key` возвращает его, `DELETE key` удаляет.
- **Папок в S3 нет**: «папка» `trip/` — это общий префикс ключей. Приложение запрашивает список с
  `Delimiter="/"`, и S3 возвращает подпапки в `CommonPrefixes`. Кнопка «Новая папка» создаёт пустой
  объект с ключом `имя/`, чтобы папка была видна до загрузки файлов.
- **Подпись к фото** хранится в пользовательских метаданных объекта (`x-amz-meta-caption`).
  Заголовки метаданных должны быть ASCII, поэтому кириллица кодируется (URL-encoding) при записи и
  декодируется при чтении.
- **Просмотр и скачивание** идут через приложение (`/buckets/<bucket>/object/raw?key=...`): оно
  читает объект из S3 потоком и отдаёт браузеру, бакет остаётся приватным.
- **Presigned URL** — временная подписанная ссылка прямо в хранилище (на странице объекта, 1 час):
  даёт доступ к приватному объекту без ключей.
- **Удаление бакета.** S3 удаляет пустой бакет. Флаг «вместе с содержимым» запускает пакетное удаление до 1000 записей за запрос. Для версионируемого бакета приложение также удаляет версии и маркеры удаления. Если провайдер отказывает в удалении отдельного объекта, операция сообщает об ошибке.
- **Список объектов** выдаётся страницами (`MaxKeys` + `ContinuationToken`), в галерее — по 60.
- **Ошибки S3** (`NoSuchBucket`, `BucketAlreadyExists`, `AccessDenied`, `SignatureDoesNotMatch`, …)
  переводятся в понятные сообщения на русском.

Используемые операции S3 API: `ListBuckets`, `CreateBucket`, `DeleteBucket`, `ListObjectsV2`,
`PutObject`, `GetObject`, `HeadObject`, `DeleteObject`, `DeleteObjects`, `ListObjectVersions`,
а также локальная генерация presigned URL.

## 6. JSON API

| Метод и путь | Действие |
|---|---|
| `GET /api/buckets` | список бакетов |
| `POST /api/buckets` с телом `{"name": "..."}` или `?name=...` | создать бакет |
| `DELETE /api/buckets/<bucket>[?force=true]` | удалить бакет (`force` — вместе с содержимым) |
| `GET /api/buckets/<bucket>/objects[?prefix=&token=&limit=]` | список объектов и папок, лимит от 1 до 1000 |
| `PUT /api/buckets/<bucket>/object?key=...[&caption=]` | записать объект (тело запроса = значение) |
| `GET /api/buckets/<bucket>/object?key=...` | прочитать объект |
| `GET /api/buckets/<bucket>/object/meta?key=...` | метаданные объекта |
| `DELETE /api/buckets/<bucket>/object?key=...` | удалить объект (ключ с `/` на конце — папку целиком) |
| `GET /health` | проверка работоспособности |

Примеры (PowerShell, `curl.exe`):

```powershell
$bucket = 'lab2-s3-' + [guid]::NewGuid().ToString('N').Substring(0, 10)
$api = 'http://localhost:8000/api/buckets'
$object = "$api/$bucket/object?key=greeting.txt"
curl.exe -i -X POST "${api}?name=$bucket"
curl.exe -i -X PUT "$object" -H "Content-Type: text/plain" --data-binary "Hello, S3!"
curl.exe "$api/$bucket/objects"
curl.exe "$object"
curl.exe -i -X DELETE "$api/$bucket"
curl.exe -i -X DELETE "$object"
curl.exe -i -X DELETE "$api/$bucket"
```
