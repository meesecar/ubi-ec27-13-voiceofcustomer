# Data Model: `001-skeleton`

**Branch**: `001-skeleton` | **Date**: 2026-12-20 | **Spec**: [spec.md](./spec.md)

`001-skeleton` introduces **no persistent database tables** (the 9 PostgreSQL tables are owned by feature `002-schema`). This document defines the runtime/wire models and configuration structures introduced by the foundation.

## 1. ServiceHealthStatus (Response Payload)

Represents the live operational status returned by `GET /health`.

| Field | Type | Required | Constraints / Allowed Values | Description |
|-------|------|----------|------------------------------|-------------|
| `status` | `string` | Yes | `"ok"` \| `"degraded"` | Overall service readiness |
| `database` | `string` | Yes | `"ok"` \| `"unavailable"` | Result of lightweight DB connectivity probe (`SELECT 1`) |
| `timestamp` | `string` (ISO 8601 UTC) | Yes | RFC 3339 timestamp | Time at which the health check completed |

**State rules**:
- `database == "ok"` ⇒ `status == "ok"` (HTTP `200`).
- `database == "unavailable"` ⇒ `status == "degraded"` (HTTP `503`).

## 2. ErrorResponse (Uniform Error Envelope)

Returned by global exception handlers (`backend/app/core/errors.py`) for handled HTTP errors, validation errors, and unexpected internal failures.

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| `error.code` | `string` | Yes | Upper snake case (e.g., `INTERNAL_ERROR`, `VALIDATION_ERROR`, `HTTP_404`) | Machine-readable error category |
| `error.message` | `string` | Yes | Safe, human-readable text; no stack traces or secrets | Summary suitable for callers |
| `error.request_id` | `string` | Yes | Matches `X-Request-ID` header (UUID4 if not supplied) | Correlation ID for log lookup |

## 3. DiagnosticEntry (Structured JSON Log Line)

Emitted to `stdout` by `structlog` (`backend/app/logging.py`) on every request and lifecycle event.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `timestamp` | `string` (ISO 8601 UTC) | Yes | Event timestamp |
| `level` | `string` | Yes | `info`, `warning`, `error`, `debug` |
| `event` | `string` | Yes | Concise log event message |
| `request_id` | `string` | Conditional | Present on all request-scoped log entries |
| `method` | `string` | Conditional | HTTP method for request completion logs |
| `path` | `string` | Conditional | Request path (no query secrets) |
| `status_code` | `integer` | Conditional | HTTP response code |
| `duration_ms` | `number` | Conditional | Request latency in milliseconds |

**Validation rule**: Sensitive values (`POSTGRES_PASSWORD`, `DATABASE_URL` password, `JWT_SECRET`, `LLM_API_KEY`) MUST NEVER be serialized into log entries.

## 4. EnvironmentSettings (Externalized Configuration)

Validated by `pydantic-settings` in `backend/app/config.py`; documented with dummy values in root `.env.example` and `frontend/.env.example`.

| Variable | Scope | Sensitive | Example Placeholder | Required in `001-skeleton` |
|----------|-------|-----------|---------------------|----------------------------|
| `POSTGRES_USER` | Compose / Postgres | No | `voc` | Yes |
| `POSTGRES_PASSWORD` | Compose / Postgres | Yes | `change_me` | Yes |
| `POSTGRES_DB` | Compose / Postgres | No | `voc` | Yes |
| `DATABASE_URL` | Backend / Pipeline | Yes | `postgresql+psycopg://voc:change_me@postgres:5432/voc` | Yes |
| `JWT_SECRET` | Backend (reserved for `005-auth`) | Yes | `change_me` | Present in `.env.example` |
| `JWT_EXPIRE_MINUTES` | Backend (reserved for `005-auth`) | No | `60` | Present in `.env.example` |
| `OLLAMA_BASE_URL` | Backend / AI | No | `http://host.docker.internal:11434` | Present in `.env.example` |
| `LLM_MODEL` | Backend / AI | No | `llama3.2:3b` | Present in `.env.example` |
| `EMBED_MODEL` | Backend / AI | No | `nomic-embed-text` | Present in `.env.example` |
| `LLM_PROVIDER` | Backend / AI | No | `ollama` | Present in `.env.example` |
| `VITE_API_BASE_URL` | Frontend | No | `http://localhost:8000` | Yes |
| `CFPB_PRODUCTS` | Pipeline | No | `Credit card,Mortgage,Checking or savings account` | Present in `.env.example` |

## 5. Persistent Entities

- **None in `001-skeleton`**. `infra/postgres/init.sql` only executes `CREATE EXTENSION IF NOT EXISTS vector;` so PostgreSQL is ready for `002-schema` Alembic migrations.
