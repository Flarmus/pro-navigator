.PHONY: up down api web seed test lint migrate eval e2e

up:            ## Поднять всё в Docker
	docker compose up --build

down:
	docker compose down

api:           ## Бэкенд локально (нужен Postgres с pgvector)
	cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload

web:           ## Фронтенд локально
	cd frontend && npm run dev

seed:
	cd backend && uv run python -m app.seed --reset

migrate:
	cd backend && uv run alembic upgrade head

test:
	cd backend && uv run pytest
	cd frontend && npm test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app
	cd frontend && npm run lint

eval:          ## Оценка качества ИИ на размеченных портретах → docs/eval.md
	cd backend && uv run python -m app.eval ../docs/eval.md

e2e:           ## Сквозные сценарии по ролям в мобильном Chromium (Playwright)
	cd frontend && npx playwright test
