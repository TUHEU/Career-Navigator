# One backend image, two roles: the core API (default) or the stateless AI engine service (override CMD).
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY backend ./backend
COPY database/models ./database/models
# Persistent data (users, jobs, trips…) lives on a volume mounted at /data
RUN useradd --uid 10001 --create-home app && mkdir -p /data && chown -R app:app /data /app
USER 10001
ENV DB_PATH=/data/store.json TRIPS_PATH=/data/trips.json UPLOAD_DIR=/data/uploads MODEL_DIR=/app/database/models APP_ENV=production SERVICE_NAME=core-api
EXPOSE 8000 8001
HEALTHCHECK --interval=15s --timeout=4s --start-period=25s --retries=4 \
  CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/health' if os.environ.get('SERVICE_NAME','core-api')=='core-api' else 'http://127.0.0.1:'+os.environ.get('PORT','8001')+'/health', timeout=3)"
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
