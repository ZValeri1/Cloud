# Лабораторная работа №2. Веб-приложение с использованием протокола S3

Дисциплина: «Разработка с использованием облачных платформ».

**S3 Gallery** — веб-приложение для работы с бакетами и объектами по протоколу S3. Его можно подключить к облачному хранилищу или проверить локально с SeaweedFS.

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
- **VK Cloud Object Storage** — облачное S3-хранилище (подойдёт и Yandex Object Storage, Selectel, MinIO).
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

### VK Cloud

1. Зарегистрироваться на https://cloud.vk.com и войти в личный кабинет (для работы сервисов
   может потребоваться пополнить баланс или активировать приветственный бонус).
2. Открыть раздел **Объектное хранилище** (Object Storage).
3. Создать **аккаунт доступа** (раздел «Аккаунты» → «Добавить аккаунт»). После создания будут показаны
   **Access Key ID** и **Secret Key** — сохраните Secret Key сразу, повторно он не показывается.
4. (Необязательно) Создать первый бакет в консоли — бакеты также создаются из приложения.

Параметры подключения VK Cloud (Москва):

| Параметр | Значение |
|---|---|
| Endpoint | `https://hb.ru-msk.vkcloud-storage.ru` |
| Регион | `ru-msk` |

Для Казахстана: `https://hb.kz-ast.vkcloud-storage.ru`, регион `kz-ast`.
### Yandex Cloud

Создайте сервисный аккаунт в отдельном учебном каталоге, назначьте ему роль `storage.admin` в этом каталоге и выпустите статический ключ доступа. Для подключения укажите `https://storage.yandexcloud.net` и регион `ru-central1`. Приложение может создать первый приватный бакет после подключения. [Настройка boto3](https://yandex.cloud/ru/docs/storage/tools/boto) · [Создание бакета](https://yandex.cloud/ru/docs/storage/operations/buckets/create)

## 3. Настройка и запуск с облачным S3

Скопировать `.env.example` в `.env` и вписать ключи:

```
S3_ENDPOINT_URL=https://hb.ru-msk.vkcloud-storage.ru
S3_REGION=ru-msk
S3_ACCESS_KEY_ID=<Access Key ID>
S3_SECRET_ACCESS_KEY=<Secret Key>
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
| `S3_BUCKET_LOCATION` | необязательный `LocationConstraint` при создании бакетов. Для VK Cloud и Yandex Cloud оставьте пустым. Для AWS вне `us-east-1` укажите регион бакета |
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

```powershell
docker compose up -d --build     # http://localhost:8000
docker compose ps
Invoke-RestMethod http://localhost:8000/api/buckets
```

Ключи передаются в контейнер из `.env` через `env_file` в `docker-compose.yaml`.
Успешный `GET /api/buckets` проверяет доступ к S3. `GET /health` проверяет только процесс Flask. Если локальный стенд ещё запущен, остановите его перед использованием того же порта для облачного режима.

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
