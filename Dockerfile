# ============================================================================
# StuBase web application image (stateless WSGI service)
#
# Build:  docker build -t stubase:latest .
# Run:    docker compose up   (uses docker-compose.yml for the full stack)
#
# The service is stateless: only PostgreSQL holds data. File storage goes to
# Cloudflare R2 (object storage) via the R2_* env vars, so no local volume is
# needed for uploads.
# ============================================================================
FROM python:3.11-slim

# Don't let Python buffer logs (better docker logs / file capture).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FLASK_APP=wsgi

WORKDIR /app

# Install dependencies first so the layer is cached when code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn

# Copy application source.
COPY . .

# Non-root user for the worker process.
RUN useradd -m -u 10001 stubase
USER stubase

EXPOSE 5000

# WSGI entry point defined in wsgi.py.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", \
     "--threads", "4", "--timeout", "120", "wsgi:app"]
