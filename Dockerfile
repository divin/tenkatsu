# Build stage: compile the Zola site to static files.
FROM python:3.12-slim AS site
# The zola image is scratch-based, so borrow just the binary.
COPY --from=ghcr.io/getzola/zola:v0.23.6 /zola /usr/local/bin/zola
WORKDIR /site
COPY site/ ./
RUN zola build

# Runtime stage: install the Python app and serve the built site.
FROM python:3.12-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends tzdata && \
    rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src/ ./src/
COPY --from=site /site/public/ ./site/public/
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
USER 1000:1000

EXPOSE 8000
CMD ["uvicorn", "tenkatsu.app:app", "--host", "0.0.0.0", "--port", "8000"]
