import mimetypes
import re
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import quote, unquote

from botocore.exceptions import BotoCoreError, ClientError

BUCKET_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".avif"}
TEXT_PREVIEW_LIMIT = 100 * 1024
ACTIVE_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "image/svg+xml", "text/xml", "application/xml"}

ERRORS = {
    "NoSuchBucket": ("Бакет не найден", 404),
    "NoSuchKey": ("Объект не найден", 404),
    "404": ("Объект не найден", 404),
    "NotFound": ("Объект не найден", 404),
    "BucketAlreadyExists": ("Это имя уже занято: имена бакетов уникальны для всех пользователей хранилища", 409),
    "BucketAlreadyOwnedByYou": ("У вас уже есть бакет с таким именем", 409),
    "BucketNotEmpty": ("Бакет не пуст: удалите объекты или отметьте «удалить вместе с содержимым»", 409),
    "InvalidBucketName": ("Недопустимое имя бакета", 400),
    "TooManyBuckets": ("Достигнут лимит количества бакетов", 400),
    "AccessDenied": ("Доступ запрещён: у ключей нет прав на эту операцию", 403),
    "InvalidAccessKeyId": ("Неверный Access Key ID", 403),
    "SignatureDoesNotMatch": ("Неверный Secret Key: подпись запроса не совпадает", 403),
    "EntityTooLarge": ("Файл слишком большой", 413),
}


class StorageError(Exception):
    def __init__(self, message: str, code: str = "Error", status: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


@dataclass
class Bucket:
    name: str
    created: datetime | None


@dataclass
class Folder:
    prefix: str
    name: str


@dataclass
class ObjectInfo:
    key: str
    size: int
    modified: datetime | None

    @property
    def name(self) -> str:
        return self.key.rstrip("/").rsplit("/", 1)[-1]

    @property
    def is_image(self) -> bool:
        return is_image_key(self.key)


@dataclass
class Listing:
    bucket: str
    prefix: str
    folders: list[Folder]
    objects: list[ObjectInfo]
    next_token: str | None


@dataclass
class ObjectDetails:
    key: str
    size: int
    content_type: str
    modified: datetime | None
    etag: str
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.key.rstrip("/").rsplit("/", 1)[-1]

    @property
    def is_image(self) -> bool:
        return self.content_type.startswith("image/") or is_image_key(self.key)

    @property
    def is_text(self) -> bool:
        ct = self.content_type
        return ct.startswith("text/") or ct in ("application/json", "application/xml")

    @property
    def caption(self) -> str:
        return self.metadata.get("caption", "")


def is_image_key(key: str) -> bool:
    dot = key.rfind(".")
    return dot != -1 and key[dot:].lower() in IMAGE_EXT


def validate_bucket_name(name: str) -> str:
    name = name.strip() if isinstance(name, str) else ""
    if not BUCKET_NAME_RE.match(name) or ".." in name or IP_RE.match(name) or name.startswith("xn--"):
        raise StorageError(
            "Имя бакета: 3–63 символа, только строчные латинские буквы, цифры, точки и дефисы; "
            "начинается и заканчивается буквой или цифрой",
            "InvalidBucketName",
            400,
        )
    return name


def validate_key(key: str) -> str:
    key = (key or "").strip().lstrip("/")
    if not key:
        raise StorageError("Ключ объекта не может быть пустым", "InvalidKey", 400)
    if len(key.encode("utf-8")) > 1024:
        raise StorageError("Ключ объекта длиннее 1024 байт", "InvalidKey", 400)
    return key


def normalize_prefix(prefix: str) -> str:
    prefix = (prefix or "").strip().strip("/")
    return f"{prefix}/" if prefix else ""


def is_active_content(content_type: str) -> bool:
    return (content_type or "").split(";", 1)[0].strip().lower() in ACTIVE_CONTENT_TYPES


def safe_download_headers(content_type: str) -> dict[str, str]:
    headers = {"X-Content-Type-Options": "nosniff"}
    if is_active_content(content_type):
        headers["Content-Security-Policy"] = "sandbox"
    return headers


def guess_content_type(key: str, fallback: str = "application/octet-stream") -> str:
    return mimetypes.guess_type(key)[0] or fallback


def _translate(err: Exception) -> StorageError:
    if isinstance(err, StorageError):
        return err
    if isinstance(err, ClientError):
        code = err.response.get("Error", {}).get("Code", "Error")
        message, status = ERRORS.get(code, (None, None))
        if message is None:
            detail = err.response.get("Error", {}).get("Message") or code
            status = err.response.get("ResponseMetadata", {}).get("HTTPStatusCode") or 502
            message = f"Ошибка S3 ({code}): {detail}"
        return StorageError(message, code, status)
    if isinstance(err, BotoCoreError):
        return StorageError(f"Не удалось обратиться к хранилищу: {err}", type(err).__name__, 502)
    return StorageError(str(err), type(err).__name__, 500)


def _s3_call(method):
    def wrapper(self, *args, **kwargs):
        if self.client is None:
            raise StorageError(
                "Укажите S3_ACCESS_KEY_ID и S3_SECRET_ACCESS_KEY в настройках",
                "MissingS3Credentials",
                503,
            )
        try:
            return method(self, *args, **kwargs)
        except (ClientError, BotoCoreError) as err:
            raise _translate(err) from err

    wrapper.__name__ = method.__name__
    wrapper.__doc__ = method.__doc__
    return wrapper


class S3Storage:
    def __init__(self, client, endpoint: str = "", region: str = "", *, public_client=None, bucket_location=""):
        self.client = client
        self.endpoint = endpoint
        self.region = region
        self.public_client = public_client if public_client is not None else client
        self.bucket_location = bucket_location

    @classmethod
    def from_config(cls, config) -> "S3Storage":
        import boto3
        from botocore.config import Config

        access_key = config.get("S3_ACCESS_KEY_ID")
        secret_key = config.get("S3_SECRET_ACCESS_KEY")
        endpoint = config.get("S3_ENDPOINT_URL") or ""
        region = config.get("S3_REGION") or ""
        if not access_key or not secret_key:
            return cls(None, endpoint, region)

        session = boto3.session.Session()
        client_params = dict(
            service_name="s3",
            region_name=region or None,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": config.get("S3_ADDRESSING_STYLE") or "path"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=5,
                read_timeout=30,
            ),
        )
        public_endpoint = config.get("S3_PUBLIC_ENDPOINT_URL")
        client = session.client(endpoint_url=endpoint or None, **client_params)
        public_client = None
        if public_endpoint and public_endpoint != endpoint:
            public_client = session.client(endpoint_url=public_endpoint, **client_params)
        return cls(
            client,
            endpoint,
            region,
            public_client=public_client,
            bucket_location=config.get("S3_BUCKET_LOCATION") or "",
        )

    @_s3_call
    def list_buckets(self) -> list[Bucket]:
        response = self.client.list_buckets()
        buckets = [Bucket(b["Name"], b.get("CreationDate")) for b in response.get("Buckets", [])]
        return sorted(buckets, key=lambda b: b.name)

    @_s3_call
    def create_bucket(self, name: str) -> str:
        name = validate_bucket_name(name)
        params = {"Bucket": name}
        if self.bucket_location:
            params["CreateBucketConfiguration"] = {"LocationConstraint": self.bucket_location}
        self.client.create_bucket(**params)
        return name

    @_s3_call
    def delete_bucket(self, name: str, force: bool = False) -> int:
        deleted = self.empty_bucket(name) if force else 0
        self.client.delete_bucket(Bucket=name)
        return deleted

    @_s3_call
    def empty_bucket(self, name: str) -> int:
        deleted = self._delete_prefix(name, "")
        return deleted + self._delete_versions(name)

    def _delete_versions(self, name: str) -> int:
        deleted = 0
        while True:
            try:
                page = self.client.list_object_versions(Bucket=name, MaxKeys=1000)
            except ClientError as error:
                if error.response.get("Error", {}).get("Code") in ("NotImplemented", "MethodNotAllowed", "501"):
                    return deleted
                raise
            items = [
                {"Key": v["Key"], "VersionId": v["VersionId"]}
                for v in page.get("Versions", []) + page.get("DeleteMarkers", [])
            ]
            if not items:
                return deleted
            self._delete_batch(name, items)
            deleted += len(items)

    def _delete_batch(self, bucket: str, items: list[dict]) -> None:
        result = self.client.delete_objects(Bucket=bucket, Delete={"Objects": items, "Quiet": True})
        errors = result.get("Errors", [])
        if errors:
            error = errors[0]
            code = error.get("Code") or "DeleteFailed"
            message, status = ERRORS.get(code, (error.get("Message") or "Ошибка S3", 502))
            raise StorageError(f"Не удалось удалить «{error.get('Key', '')}»: {message}", code, status)

    @_s3_call
    def list_objects(self, bucket: str, prefix: str = "", token: str | None = None, page_size: int = 60) -> Listing:
        prefix = normalize_prefix(prefix)
        params = {"Bucket": bucket, "Prefix": prefix, "Delimiter": "/", "MaxKeys": page_size}
        if token:
            params["ContinuationToken"] = token
        page = self.client.list_objects_v2(**params)
        folders = [
            Folder(p["Prefix"], p["Prefix"][len(prefix):].rstrip("/"))
            for p in page.get("CommonPrefixes", [])
        ]
        objects = [
            ObjectInfo(o["Key"], o.get("Size", 0), o.get("LastModified"))
            for o in page.get("Contents", [])
            if o["Key"] != prefix
        ]
        next_token = page.get("NextContinuationToken") if page.get("IsTruncated") else None
        return Listing(bucket, prefix, folders, objects, next_token)

    @_s3_call
    def create_folder(self, bucket: str, prefix: str, name: str) -> str:
        name = (name or "").strip().strip("/")
        if not name or "/" in name:
            raise StorageError("Имя папки не может быть пустым и содержать «/»", "InvalidKey", 400)
        key = validate_key(normalize_prefix(prefix) + name + "/")
        self.client.put_object(Bucket=bucket, Key=key, Body=b"")
        return key

    @_s3_call
    def put_file(self, bucket: str, key: str, fileobj, content_type: str | None = None, caption: str = "") -> str:
        key = validate_key(key)
        params = {
            "Bucket": bucket,
            "Key": key,
            "Body": fileobj,
            "ContentType": content_type or guess_content_type(key),
        }
        caption = (caption or "").strip()
        if caption:
            params["Metadata"] = {"caption": quote(caption)}
        self.client.put_object(**params)
        return key

    @_s3_call
    def put_text(self, bucket: str, key: str, text: str) -> str:
        key = validate_key(key)
        self.client.put_object(
            Bucket=bucket,
            Key=key,
            Body=(text or "").encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )
        return key

    @_s3_call
    def head(self, bucket: str, key: str) -> ObjectDetails:
        response = self.client.head_object(Bucket=bucket, Key=key)
        metadata = {k: unquote(v) for k, v in (response.get("Metadata") or {}).items()}
        return ObjectDetails(
            key=key,
            size=response.get("ContentLength", 0),
            content_type=response.get("ContentType") or guess_content_type(key),
            modified=response.get("LastModified"),
            etag=(response.get("ETag") or "").strip('"'),
            metadata=metadata,
        )

    @_s3_call
    def open(self, bucket: str, key: str):
        response = self.client.get_object(Bucket=bucket, Key=key)
        return (
            response["Body"],
            response.get("ContentType") or guess_content_type(key),
            response.get("ContentLength"),
        )

    @_s3_call
    def read_text(self, bucket: str, key: str, limit: int = TEXT_PREVIEW_LIMIT) -> tuple[str, bool]:
        try:
            response = self.client.get_object(Bucket=bucket, Key=key, Range=f"bytes=0-{limit}")
        except ClientError as err:
            if err.response.get("Error", {}).get("Code") == "InvalidRange":
                return "", False
            raise
        body = response["Body"]
        try:
            data = body.read()
        finally:
            body.close()
        truncated = len(data) > limit
        return data[:limit].decode("utf-8", errors="replace"), truncated

    @_s3_call
    def presigned_url(self, bucket: str, key: str, expires: int = 3600) -> str:
        return self.public_client.generate_presigned_url(
            "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=expires
        )

    @_s3_call
    def delete_object(self, bucket: str, key: str) -> None:
        if not key:
            raise StorageError("Ключ объекта не может быть пустым", "InvalidKey", 400)
        if key.endswith("/"):
            self._delete_prefix(bucket, key)
        else:
            self.client.delete_object(Bucket=bucket, Key=key)

    def _delete_prefix(self, bucket: str, prefix: str) -> int:
        deleted = 0
        while True:
            page = self.client.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=1000)
            keys = [{"Key": obj["Key"]} for obj in page.get("Contents", [])]
            if not keys:
                return deleted
            self._delete_batch(bucket, keys)
            deleted += len(keys)
