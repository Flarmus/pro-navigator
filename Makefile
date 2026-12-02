.PHONY: up down api web seed test lint migrate

up:            ## Поднять всё в Docker
	docker compose up --build

down:
	docker compose down

api:           ## Бэкенд локально (нужен Postgres с pgvector)
	cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload

web:           ## Фронтенд локально
	cd frontend && npm run dev

seed:
	cd backend && uv run python -m app.seed

migrate:
	cd backend && uv run alembic upgrade head

test:
	cd backend && uv run pytest

lint:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app
	cd frontend && npm run lint
