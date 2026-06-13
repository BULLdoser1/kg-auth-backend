# KG Auth Backend

Базовая заготовка авторизации для FastAPI-проектов.

## Что есть

- регистрация пользователя;
- логин по email/password;
- JWT access token;
- refresh token в PostgreSQL с отзывом при logout;
- `/auth/me` для текущего пользователя;
- async SQLAlchemy + asyncpg;
- Alembic-миграции;
- минимальные тесты auth-flow.

## Запуск

```bash
make setup
make dev
```

API будет доступен на `http://127.0.0.1:8000`.

Swagger: `http://127.0.0.1:8000/docs`.

## Полезные команды

```bash
make db       # поднять PostgreSQL и Redis
make migrate  # применить миграции
make test     # запустить тесты
make dev      # запустить API
```

`make test` использует отдельную базу `kg_auth_test`, потому что тесты пересоздают таблицы.

После изменений зависимостей:

```bash
source .venv/bin/activate
pip install -e ".[dev]"
```

## Auth endpoints

```text
POST /api/v1/auth/register
POST /api/v1/auth/login
POST /api/v1/auth/refresh
POST /api/v1/auth/logout
GET  /api/v1/auth/me
```
