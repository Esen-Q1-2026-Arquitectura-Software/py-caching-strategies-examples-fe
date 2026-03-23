FROM python:3.13-slim

# Install uv (https://docs.astral.sh/uv/guides/integration/docker/)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Install dependencies first — Docker layer cache re-runs only when these change
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

EXPOSE 5000

# Run via uv so the project venv is used automatically
CMD ["uv", "run", "main.py"]
