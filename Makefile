.PHONY: up down test lint pipeline migrate seed

up:
	docker compose up --build -d

down:
	docker compose down

test:
	cd backend && uv run pytest --cov

lint:
	cd backend && uv run ruff check .
	cd frontend && npm run lint

pipeline:
	docker compose --profile pipeline run --rm pipeline

migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -m scripts.seed
