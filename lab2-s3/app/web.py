from urllib.parse import quote

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    stream_with_context,
    url_for,
)

from .storage import StorageError, is_active_content, normalize_prefix, safe_download_headers

web = Blueprint("web", __name__)


def storage():
    return current_app.extensions["storage"]


def back_to_bucket(bucket: str, prefix: str = ""):
    return redirect(url_for("web.bucket", bucket=bucket, prefix=normalize_prefix(prefix) or None))


def breadcrumbs(prefix: str) -> list[tuple[str, str]]:
    crumbs, path = [], ""
    for part in [p for p in prefix.split("/") if p]:
        path += part + "/"
        crumbs.append((part, path))
    return crumbs


def safe_filename(filename: str) -> str:
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    return name or "file"


@web.get("/")
def index():
    try:
        buckets = storage().list_buckets()
        error = None
    except StorageError as err:
        buckets, error = [], err.message
    return render_template("index.html", buckets=buckets, error=error)


@web.post("/buckets")
def create_bucket():
    name = storage().create_bucket(request.form.get("name", ""))
    flash(f"Бакет «{name}» создан", "success")
    return back_to_bucket(name)


@web.post("/buckets/<bucket>/delete")
def delete_bucket(bucket):
    force = request.form.get("force") == "on"
    deleted = storage().delete_bucket(bucket, force=force)
    suffix = f" вместе с объектами ({deleted})" if deleted else ""
    flash(f"Бакет «{bucket}» удалён{suffix}", "success")
    return redirect(url_for("web.index"))


@web.get("/buckets/<bucket>")
def bucket(bucket):
    prefix = request.args.get("prefix", "")
    token = request.args.get("token") or None
    try:
        listing = storage().list_objects(bucket, prefix, token)
    except StorageError as err:
        flash(err.message, "error")
        return redirect(url_for("web.index"))
    return render_template(
        "bucket.html",
        listing=listing,
        crumbs=breadcrumbs(listing.prefix),
        token=token,
    )


@web.post("/buckets/<bucket>/upload")
def upload(bucket):
    prefix = normalize_prefix(request.form.get("prefix", ""))
    caption = request.form.get("caption", "")
    files = [f for f in request.files.getlist("files") if f and f.filename]
    if not files:
        flash("Выберите хотя бы один файл", "error")
        return back_to_bucket(bucket, prefix)
    for file in files:
        storage().put_file(bucket, prefix + safe_filename(file.filename), file.stream, file.mimetype or None, caption)
    flash(f"Загружено файлов: {len(files)}", "success")
    return back_to_bucket(bucket, prefix)


@web.post("/buckets/<bucket>/text")
def put_text(bucket):
    prefix = normalize_prefix(request.form.get("prefix", ""))
    key = storage().put_text(bucket, prefix + request.form.get("key", "").strip(), request.form.get("value", ""))
    flash(f"Запись «{key}» сохранена", "success")
    return redirect(url_for("web.object_page", bucket=bucket, key=key))


@web.post("/buckets/<bucket>/folder")
def create_folder(bucket):
    prefix = request.form.get("prefix", "")
    key = storage().create_folder(bucket, prefix, request.form.get("name", ""))
    flash(f"Папка «{key}» создана", "success")
    return back_to_bucket(bucket, key)


@web.get("/buckets/<bucket>/object")
def object_page(bucket):
    key = request.args.get("key", "")
    if not key:
        abort(400)
    try:
        details = storage().head(bucket, key)
    except StorageError as err:
        flash(err.message, "error")
        return back_to_bucket(bucket, key.rsplit("/", 1)[0] if "/" in key else "")
    text, truncated = ("", False)
    if details.is_text and details.size:
        text, truncated = storage().read_text(bucket, key)
    parent = key.rsplit("/", 1)[0] + "/" if "/" in key else ""
    return render_template(
        "object.html",
        bucket=bucket,
        obj=details,
        text=text,
        truncated=truncated,
        presigned=storage().presigned_url(bucket, key),
        parent=parent,
        crumbs=breadcrumbs(parent),
    )


@web.get("/buckets/<bucket>/object/raw")
def object_raw(bucket):
    key = request.args.get("key", "")
    if not key:
        abort(400)
    try:
        body, content_type, length = storage().open(bucket, key)
    except StorageError as err:
        abort(err.status if err.status in (403, 404) else 502)
    filename = key.rsplit("/", 1)[-1]
    download = request.args.get("download") or is_active_content(content_type)
    disposition = "attachment" if download else "inline"
    headers = {"Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(filename)}"}
    headers.update(safe_download_headers(content_type))
    if length is not None:
        headers["Content-Length"] = str(length)
    response = Response(
        stream_with_context(body.iter_chunks(64 * 1024)),
        content_type=content_type,
        headers=headers,
    )
    response.call_on_close(body.close)
    return response


@web.post("/buckets/<bucket>/object/delete")
def delete_object(bucket):
    key = request.form.get("key", "")
    storage().delete_object(bucket, key)
    flash(f"«{key}» удалён", "success")
    parent = key.rstrip("/").rsplit("/", 1)[0] if "/" in key.rstrip("/") else ""
    return back_to_bucket(bucket, parent)
