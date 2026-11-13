FROM node:22-slim AS frontend

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements.txt requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-api.txt

COPY src ./src
COPY prompts ./prompts
COPY data ./data
COPY --from=frontend /app/web ./web

EXPOSE 8000

CMD ["sh", "-c", "uvicorn dashboard.api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
