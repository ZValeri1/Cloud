FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY download_model.py .
RUN python download_model.py && chmod 0644 models/*.onnx
COPY app.py detector.py labels.py ./
COPY static ./static
COPY templates ./templates

USER 10001
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=2s --start-period=10s --retries=8 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=1).close()"
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--threads", "2", "--timeout", "60", "app:create_app()"]
