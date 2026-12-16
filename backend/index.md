# FastAPI Backend Skill Set — Index

Python + FastAPI production skill set. References are conditional defaults. Inspect existing project evidence before asking unresolved material questions. Apply only relevant sections.

## Stack
FastAPI ≥0.121.0 for function-scoped dependencies · Python 3.13 · Pydantic v2 · SQLAlchemy 2.0 (async) · asyncpg · Alembic · Redis · workload-selected workers · pytest + pytest-asyncio · httpx · uv

---

## Skills

### Foundation
| File | What it covers |
|------|---------------|
| [setup.md](./setup.md) | Project scaffold from zero — uv bootstrap, folder structure (monolith/microservice/platform), pyproject.toml, Pydantic Settings, DB engine, Alembic, auth scaffold, app factory, first feature, Docker, verification |
| [models-schemas.md](./models-schemas.md) | SQLAlchemy 2.0 mapped columns, BaseModel with timestamps, relationships, Pydantic v2 schemas, enums, validators, model ↔ schema separation |
| [database.md](./database.md) | Async engine configuration, session factory, transaction patterns, connection pooling, Redis client, MongoDB with Beanie, Alembic migration workflow |
| [dependency-injection.md](./dependency-injection.md) | FastAPI `Depends()` patterns, DB session dep, auth deps, service deps, chained deps, dep overrides for testing, RBAC permission deps |

### API Layer
| File | What it covers |
|------|---------------|
| [routers-endpoints.md](./routers-endpoints.md) | APIRouter organisation, versioning (`/api/v1/`), response models, status codes, path/query/body params, background tasks, OpenAPI docs customisation |
| [authentication.md](./authentication.md) | JWT access/refresh tokens, First-party login and OIDC Authorization Code + PKCE, login/logout/refresh endpoints, RBAC roles, `Can` permission dep, Google/GitHub OAuth2 option |
| [crud-patterns.md](./crud-patterns.md) | Scoped queries, optimistic concurrency, offset + keyset pagination, filtering, sorting, bulk insert/update/delete, soft delete |
| [file-uploads.md](./file-uploads.md) | Multipart form uploads, magic byte validation, S3/R2 presigned URL flow, upload progress, Vercel Blob option, delete patterns |
| [websockets.md](./websockets.md) | WebSocket endpoint, ConnectionManager (rooms/broadcast), authorized session or single-use connection ticket, graceful disconnect handling, heartbeat/ping-pong |

### Reliability
| File | What it covers |
|------|---------------|
| [error-handling.md](./error-handling.md) | AppException hierarchy, global exception handlers, structured error responses (`{ error: { code, message, field }, request_id }`), request ID logging, Sentry integration |
| [validation-middleware.md](./validation-middleware.md) | CORS, trusted hosts, rate limiting (Redis rate limiting), security headers (CSP, HSTS), request size limits, input sanitisation |
| [caching.md](./caching.md) | Redis cache-aside pattern, `@cached` decorator, cache invalidation, TTL strategy, cache key namespacing, avoid stale reads |
| [background-tasks.md](./background-tasks.md) | FastAPI `BackgroundTasks` (simple), legacy ARQ job definitions, retries, exponential backoff, scheduled jobs (cron), Celery option, job monitoring |

### Quality
| File | What it covers |
|------|---------------|
| [testing-patterns.md](./testing-patterns.md) | Testing pyramid, conftest fixtures, real test DB with per-test rollback, factory-boy, AsyncClient, auth helpers, respx for external APIs, coverage |
| [performance.md](./performance.md) | N+1 elimination, `lazy="raise"` enforcement, connection pool tuning, async best practices, `asyncio.gather()`, keyset pagination, profiling |
| [deployment.md](./deployment.md) | Multi-stage Dockerfile, non-root user, GitHub Actions CI, GHCR image push, pre-deploy migrations, secrets management, Railway/ECS/Cloud Run/VPS patterns |

---

## How to use these skills

Each reference is on-demand guidance subordinate to the persistent rules. When starting a task:

1. Identify which skill(s) apply
2. Load the relevant skill(s) into context
3. Run the **Intake** section — inspect project evidence first and ask only unresolved material questions
4. Follow only the steps tagged for the user's answers
5. Apply [engineering governance](../AGENTS.md); document justified deviations

### Skill dependencies

| Working on | Also read |
|------------|-----------|
| New project | `setup.md` + relevant architecture, authorization and verification skills; fullstack for cross-layer work |
| Any endpoint | `routers-endpoints.md` + `dependency-injection.md` |
| DB model | `models-schemas.md` + `database.md` |
| Auth | `authentication.md` + `dependency-injection.md` |
| CRUD feature | `crud-patterns.md` + `models-schemas.md` |
| File upload | `file-uploads.md` + `crud-patterns.md` |
| WebSocket feature | `websockets.md` + `authentication.md` |
| Error handling | `error-handling.md` + `routers-endpoints.md` |
| Background job | `background-tasks.md` + `error-handling.md` |
| Caching | `caching.md` + `crud-patterns.md` |
| Deployment | `deployment.md` + `testing-patterns.md` |
| Performance issue | `performance.md` + `database.md` |
| Security hardening | `validation-middleware.md` + `authentication.md` |
| Writing tests | `testing-patterns.md` + skill for the feature under test |

---

## Checklist reference

Each skill ends with a checklist. Use before marking work complete:

- `setup.md` — `uv run ruff check`, `mypy`, `/docs` loads, `/health` returns ok, migrations pass
- `models-schemas.md` — All models inherit `BaseModel`, no model leaked to response, Pydantic v2 validators used
- `database.md` — `pool_pre_ping=True`, session commits/rollbacks correct, `alembic upgrade head` clean
- `dependency-injection.md` — All deps injected via `Depends()`, no global state, test overrides wired
- `routers-endpoints.md` — All routes have `response_model`, correct status codes, OpenAPI docs accurate
- `authentication.md` — Tokens expire, refresh rotates, logout invalidates, RBAC enforced
- `crud-patterns.md` — All lists paginated, bulk ops use `execute()` not loops, soft delete consistent
- `file-uploads.md` — Magic bytes validated, file size checked, keys sanitised, presigned URLs expire
- `websockets.md` — Auth verified before WS accept, disconnect cleans up connection, heartbeat active
- `error-handling.md` — All exceptions return structured JSON, request IDs logged, 500s go to Sentry
- `validation-middleware.md` — CORS origin list correct, rate limits tested, security headers present
- `caching.md` — Cache keys namespaced, TTLs set, invalidation tested, documented consistency guarantees and stale-read tests
- `background-tasks.md` — Jobs idempotent, retries capped, dead-letter handling present
- `testing-patterns.md` — `asyncio_mode = "auto"`, per-test rollback, risk-based coverage plus critical invariant tests
- `performance.md` — `lazy="raise"` on all relationships, N+1 tests pass, pool tuned
- `deployment.md` — Non-root user, SHA-tagged image, migrations pre-deploy, secrets not in image
