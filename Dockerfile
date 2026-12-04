# NOSONAR
FROM --platform=linux/amd64 python:3.12-slim-bookworm

ARG UID=1000
ARG GID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    git \
    && addgroup --gid ${GID} app \
    && adduser --uid ${UID} --gid ${GID} --disabled-password --gecos "" app \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md manage.py /app/
COPY config /app/config
COPY apps /app/apps
COPY requirements /app/requirements
COPY scripts/entrypoint.sh /app/scripts/

ARG GIT_SSL_NO_VERIFY

RUN pip install --upgrade pip \
    && pip install -r /app/requirements/local.txt \
    && pip install debugpy==1.8.5 \
    && chmod +x /app/scripts/entrypoint.sh \
    && chown -R app:app /app

USER app

ENTRYPOINT ["sh", "/app/scripts/entrypoint.sh"]

EXPOSE 8000 5678
 