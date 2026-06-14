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

Локально с Python:

```bash
make setup
make dev
```

Полностью через Docker Compose:

```bash
make docker-migrate
make docker-dev
```

API будет доступен на `http://127.0.0.1:8000`.

Swagger: `http://127.0.0.1:8000/docs`.

## Полезные команды

```bash
make db       # поднять PostgreSQL и Redis
make migrate  # применить миграции
make docker-migrate # применить миграции из Docker-контейнера
make docker-dev # запустить API, PostgreSQL и Redis через Docker Compose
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

## Processing jobs

```text
POST  /api/v1/jobs
GET   /api/v1/jobs
GET   /api/v1/jobs/{job_id}
PATCH /api/v1/jobs/{job_id}
```

Each job update is also published to:

```text
job:{job_id}
```

## Realtime dev check

Swagger не открывает WebSocket-соединение, но через него можно отправить тестовое событие:

```text
POST /api/v1/dev/jobs/{job_id}/events
```

WebSocket endpoint:

```text
ws://127.0.0.1:8000/api/v1/ws/jobs/{job_id}?token=<access_token>
```

On connect, the WebSocket first sends the current job state as a `snapshot` event.
Further job updates are delivered from Redis Pub/Sub.
