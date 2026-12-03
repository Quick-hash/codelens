FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md README_CN.md ./
COPY codelens ./codelens
COPY docker-entrypoint.sh ./docker-entrypoint.sh

RUN pip install --no-cache-dir -e . && chmod +x docker-entrypoint.sh

ENV CODELENS_HOST=0.0.0.0
ENV CODELENS_PORT=8000

EXPOSE 8000

ENTRYPOINT ["./docker-entrypoint.sh"]
