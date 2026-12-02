import os

from flask import Flask, flash, jsonify, redirect, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from .storage import S3Storage, StorageError


def create_app(config: dict | None = None, storage: S3Storage | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-secret"),
        MAX_UPLOAD_MB=int(os.getenv("MAX_UPLOAD_MB", "50")),
        S3_ENDPOINT_URL=os.getenv("S3_ENDPOINT_URL", "https://hb.ru-msk.vkcloud-storage.ru"),
        S3_PUBLIC_ENDPOINT_URL=os.getenv("S3_PUBLIC_ENDPOINT_URL", ""),
        S3_REGION=os.getenv("S3_REGION", "ru-msk"),
        S3_BUCKET_LOCATION=os.getenv("S3_BUCKET_LOCATION", ""),
        S3_ACCESS_KEY_ID=os.getenv("S3_ACCESS_KEY_ID", ""),
        S3_SECRET_ACCESS_KEY=os.getenv("S3_SECRET_ACCESS_KEY", ""),
        S3_ADDRESSING_STYLE=os.getenv("S3_ADDRESSING_STYLE", "path"),
    )
    if config:
        app.config.update(config)
    app.config["MAX_CONTENT_LENGTH"] = app.config["MAX_UPLOAD_MB"] * 1024 * 1024

    app.extensions["storage"] = storage or S3Storage.from_config(app.config)

    from .api import api
    from .web import web

    app.register_blueprint(web)
    app.register_blueprint(api, url_prefix="/api")

    @app.context_processor
    def inject_settings():
        return {
            "s3_endpoint": app.config["S3_ENDPOINT_URL"],
            "s3_region": app.config["S3_REGION"],
            "keys_configured": bool(app.config["S3_ACCESS_KEY_ID"] and app.config["S3_SECRET_ACCESS_KEY"]),
            "max_upload_mb": app.config["MAX_UPLOAD_MB"],
        }

    @app.template_filter("filesize")
    def filesize(value):
        size = float(value or 0)
        for unit in ("Б", "КБ", "МБ", "ГБ"):
            if size < 1024 or unit == "ГБ":
                return f"{size:.0f} {unit}" if unit == "Б" else f"{size:.1f} {unit}"
            size /= 1024

    @app.template_filter("dt")
    def format_datetime(value):
        return value.strftime("%d.%m.%Y %H:%M") if value else "—"

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_err):
        message = f"Файл больше {app.config['MAX_UPLOAD_MB']} МБ"
        if request.path.startswith("/api/"):
            return jsonify(error=message, code="EntityTooLarge"), 413
        flash(message, "error")
        return redirect(request.referrer or url_for("web.index"))

    @app.errorhandler(StorageError)
    def storage_error(err: StorageError):
        if request.path.startswith("/api/"):
            return jsonify(error=err.message, code=err.code), err.status
        flash(err.message, "error")
        return redirect(request.referrer or url_for("web.index"))

    @app.get("/health")
    def health():
        return jsonify(status="UP")

    return app
