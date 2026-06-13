.PHONY: setup dev db migrate test test-db

setup:
	cp -n .env.example .env || true
	docker compose up -d
	python3 -m venv .venv
	. .venv/bin/activate && pip install -e ".[dev]"
	. .venv/bin/activate && alembic upgrade head

dev:
	. .venv/bin/activate && uvicorn app.main:app --reload

db:
	docker compose up -d

migrate:
	. .venv/bin/activate && alembic upgrade head

test-db:
	docker compose up -d postgres
	docker compose exec -T postgres createdb -U kg_auth kg_auth_test || true

test: test-db
	. .venv/bin/activate && TEST_DATABASE_URL=postgresql+asyncpg://kg_auth:kg_auth@localhost:5432/kg_auth_test pytest
