# syntax=docker/dockerfile:1

FROM python:3.15-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv

WORKDIR /app

# Install into /opt/totara-mcp inside the image (not a host .venv).
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/totara-mcp \
    PATH="/opt/totara-mcp/bin:$PATH"

COPY pyproject.toml uv.lock README.md ./
COPY src ./src

FROM base AS runtime

RUN uv sync --frozen --no-dev \
    && useradd --create-home --uid 1000 mcp \
    && chown -R mcp:mcp /app /opt/totara-mcp

USER mcp

ENV MCP_TRANSPORT=stdio

# Local stdio is the supported runtime (Cursor / Compose run). No host Python/uv required.
CMD ["totara-mcp", "--transport", "stdio"]

FROM base AS test

COPY tests ./tests

RUN uv sync --frozen --group dev \
    && useradd --create-home --uid 1000 mcp \
    && chown -R mcp:mcp /app /opt/totara-mcp

USER mcp

CMD ["pytest", "-v"]
