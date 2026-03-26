FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY scripts ./scripts
COPY AGENTS.md ARCHITECTURE.md ./
COPY docs ./docs
COPY .env.example ./
COPY config/mghtrend.toml.example ./config/mghtrend.toml.example

RUN uv sync --frozen --no-dev

ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

VOLUME ["/app/data", "/app/logs", "/app/runtime", "/app/artifacts", "/app/workspaces"]

ENTRYPOINT ["mghtrend"]
CMD ["run"]
