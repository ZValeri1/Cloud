import base64
import io
import os

from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

from detector import Detector, MIN_SCORE

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000
FORMATS = {"JPEG", "PNG", "WEBP"}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_BYTES + 64 * 1024
    detector = Detector()

    @app.get("/")
    def index():
        return render_template("index.html", threshold=round(MIN_SCORE * 100))

    @app.get("/health")
    def health():
        return jsonify(status="UP", model="SSD MobileNet V1")

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(error="Размер файла должен быть не больше 8 МБ."), 413

    @app.post("/api/detect")
    def detect():
        upload = request.files.get("image")
        if upload is None:
            return jsonify(error="Добавьте изображение в поле image."), 400
        data = upload.stream.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise RequestEntityTooLarge()

        try:
            with Image.open(io.BytesIO(data), formats=list(FORMATS)) as source:
                if source.width * source.height > MAX_PIXELS:
                    return jsonify(error="Изображение должно быть не больше 16 мегапикселей."), 413
                image = ImageOps.exif_transpose(source).convert("RGB")
        except Image.DecompressionBombError:
            return jsonify(error="Изображение должно быть не больше 16 мегапикселей."), 413
        except (UnidentifiedImageError, OSError, ValueError):
            return jsonify(error="Не удалось прочитать изображение. Выберите JPEG, PNG или WebP."), 400

        image.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
        detections = detector.detect(image)
        preview = io.BytesIO()
        image.save(preview, format="JPEG", quality=86)
        return jsonify(
            width=image.width,
            height=image.height,
            preview="data:image/jpeg;base64," + base64.b64encode(preview.getvalue()).decode("ascii"),
            detections=detections,
        )

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=int(os.getenv("APP_PORT", "8003")))
