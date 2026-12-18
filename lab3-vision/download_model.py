import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

MODEL_PATH = Path(__file__).resolve().parent / "models" / "ssd_mobilenet_v1_12-int8.onnx"
MODEL_URL = (
    "https://huggingface.co/onnxmodelzoo/ssd_mobilenet_v1_12-int8/"
    "resolve/main/ssd_mobilenet_v1_12-int8.onnx"
)
MODEL_SHA256 = "2b79e6a7fb1ec6a33f332b9b10d82d9de4b7b49dcd26b5946921bb356895c954"


def download_model() -> None:
    if MODEL_PATH.is_file():
        with MODEL_PATH.open("rb") as model:
            if hashlib.file_digest(model, "sha256").hexdigest() == MODEL_SHA256:
                return

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=MODEL_PATH.parent, delete=False) as target:
        temporary_path = Path(target.name)
    try:
        with urlopen(MODEL_URL, timeout=30) as source, temporary_path.open("wb") as target:
            checksum = hashlib.sha256()
            while chunk := source.read(1024 * 1024):
                checksum.update(chunk)
                target.write(chunk)
        if checksum.hexdigest() != MODEL_SHA256:
            raise RuntimeError("Downloaded model does not match the expected SHA-256.")
        os.replace(temporary_path, MODEL_PATH)
    finally:
        temporary_path.unlink(missing_ok=True)


if __name__ == "__main__":
    download_model()
    print(MODEL_PATH)
