FROM ghcr.io/astral-sh/uv:0.12.7@sha256:95f2aa1fe59274951cfe9b0cbc7972e879ff1004bc8945d130a32eb0dbd85945 AS uv

FROM python:3.12.15-slim@sha256:a0f57064cbdcd6285fa45f51237ab0b35ea8ebaed06a1f5973e89e19dfb86704

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH

# libgomp1: LightGBM needs it to import.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -r /var/lib/apt/lists \
    && useradd --system --uid 10001 --create-home --home-dir /home/app app

COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
# Same lockfile as development and CI.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-default-groups --no-install-project --no-cache

COPY data ./data
COPY features ./features
COPY training ./training
COPY decision ./decision
COPY serving ./serving

USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=12 --start-period=40s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
CMD ["uvicorn", "serving.online.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
