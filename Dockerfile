FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md README_CN.md ./
COPY codelens ./codelens

RUN pip install --no-cache-dir -e .

ENV CODELENS_HOST=0.0.0.0
ENV CODELENS_PORT=8000
ENV CODELENS_ALLOWED_ROOT=/workspace

EXPOSE 8000

CMD ["codelens", "serve", "--host", "0.0.0.0", "--port", "8000"]
