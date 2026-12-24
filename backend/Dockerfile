FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY config config
COPY trips trips
COPY manage.py ./
# One process with threads: requests mostly wait on other services, and the threads share the
# weather cache.
CMD ["sh", "-c", ".venv/bin/gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 8 --timeout 90"]
