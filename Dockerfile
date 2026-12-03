FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SPECSNAP_DATA_DIR=/data \
    SPECSNAP_BACKUP_DIR=/data/backups

WORKDIR /app
COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY migrations ./migrations
RUN pip install .

VOLUME /data
EXPOSE 8000

# Chạy migration rồi khởi động API + worker + janitor trong một tiến trình (ADR-011).
CMD ["sh", "-c", "alembic upgrade head && uvicorn specsnap.main:app --host 0.0.0.0 --port 8000"]
