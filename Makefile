.PHONY: up down test lint pipeline seed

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

seed:
	@echo "Seed script reserved for feature 002-schema."
