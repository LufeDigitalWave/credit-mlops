FROM python:3.12.15-slim@sha256:a0f57064cbdcd6285fa45f51237ab0b35ea8ebaed06a1f5973e89e19dfb86704

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONUNBUFFERED=1

RUN useradd --system --uid 10001 --create-home --home-dir /home/mlflow mlflow \
    && mkdir /mlartifacts && chown mlflow /mlartifacts

# Hash-pinned lock: regenerate with the command in the header of requirements.txt.
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt

USER mlflow
EXPOSE 5000
HEALTHCHECK --interval=10s --timeout=5s --retries=12 --start-period=30s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=4)"]
