import io

from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context

from .storage import StorageError, safe_download_headers

api = Blueprint("api", __name__)


def storage():
    return current_app.extensions["storage"]


def required_key() -> str:
    key = request.args.get("key", "")
    if not key:
        raise StorageError("Укажите ключ объекта: ?key=...", "MissingKey", 400)
    return key


def iso(value):
    return value.isoformat() if value else None


@api.get("/buckets")
def list_buckets():
    return jsonify([{"name": b.name, "created": iso(b.created)} for b in storage().list_buckets()])


@api.post("/buckets")
def create_bucket():
    data = request.get_json(silent=True) if request.is_json else {}
    if not isinstance(data, dict):
        raise StorageError("Тело запроса должно быть JSON-объектом", "InvalidRequest", 400)
    name = storage().create_bucket(data.get("name") or request.values.get("name", ""))
    return jsonify(name=name), 201


@api.delete("/buckets/<bucket>")
def delete_bucket(bucket):
    force = request.args.get("force", "").lower() in ("1", "true", "yes")
    deleted = storage().delete_bucket(bucket, force=force)
    return jsonify(deleted=bucket, objects_deleted=deleted)


@api.get("/buckets/<bucket>/objects")
def list_objects(bucket):
    try:
        limit = int(request.args.get("limit", "100"))
    except ValueError:
        limit = 0
    if not 1 <= limit <= 1000:
        raise StorageError("Лимит должен быть целым числом от 1 до 1000", "InvalidLimit", 400)
    listing = storage().list_objects(
        bucket,
        request.args.get("prefix", ""),
        request.args.get("token") or None,
        limit,
    )
    return jsonify(
        bucket=bucket,
        prefix=listing.prefix,
        folders=[f.prefix for f in listing.folders],
        objects=[{"key": o.key, "size": o.size, "modified": iso(o.modified)} for o in listing.objects],
        next_token=listing.next_token,
    )


@api.put("/buckets/<bucket>/object")
def put_object(bucket):
    key = required_key()
    content_type = request.content_type or None
    if content_type and content_type.startswith("application/x-www-form-urlencoded"):
        content_type = None
    key = storage().put_file(
        bucket, key, io.BytesIO(request.get_data()), content_type, request.args.get("caption", "")
    )
    return jsonify(bucket=bucket, key=key), 201


@api.get("/buckets/<bucket>/object")
def get_object(bucket):
    key = required_key()
    body, content_type, length = storage().open(bucket, key)
    headers = {"Content-Length": str(length)} if length is not None else {}
    headers.update(safe_download_headers(content_type))
    response = Response(stream_with_context(body.iter_chunks(64 * 1024)), content_type=content_type, headers=headers)
    response.call_on_close(body.close)
    return response


@api.get("/buckets/<bucket>/object/meta")
def object_meta(bucket):
    details = storage().head(bucket, required_key())
    return jsonify(
        key=details.key,
        size=details.size,
        content_type=details.content_type,
        modified=iso(details.modified),
        etag=details.etag,
        metadata=details.metadata,
    )


@api.delete("/buckets/<bucket>/object")
def delete_object(bucket):
    key = required_key()
    storage().delete_object(bucket, key)
    return jsonify(deleted=key)
