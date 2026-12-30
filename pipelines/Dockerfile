FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy lockfiles first so Docker caches installs across code-only edits.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY storage.py fetch_cfpb.py bronze_to_silver.py silver_to_gold.py quality.py load_postgres.py theme_tagger.py eval_themes.py run.py ./
COPY data/sample ./data/sample

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1

CMD ["python", "run.py", "--source", "sample"]
