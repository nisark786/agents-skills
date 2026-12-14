# Dependency compatibility and executable verification

Do not infer package support from a dated skill or a successful Markdown validator. For each consuming project record exact resolved versions, runtime, OS/container target, peer constraints, support/EOL status and relevant security advisories. Verify the lockfile on clean CI.

| Area | Required evidence |
|---|---|
| Next.js / React / TypeScript | Framework peer compatibility, supported Node LTS, production build and typecheck |
| Vitest / MSW / Playwright | Node engines, installed API shape, component and browser tests |
| FastAPI / Starlette / Pydantic | Locked versions, request lifecycle and error/serialization tests |
| SQLAlchemy / asyncpg / PostgreSQL | Transaction, concurrency and migration tests against actual supported DB versions |
| Redis / ARQ / Celery | Supported server/client combinations, failure and redelivery tests |
| PyMongo / Beanie | Async driver compatibility and migration test |
| Identity / payments / storage SDKs | Versioned API contracts, verified callbacks and negative integration tests |

The repository's examples are not a tested version matrix. FastAPI function-scoped yield dependencies require a release supporting that feature (introduced in 0.121.0); otherwise commit explicitly before returning. Do not force preview/compiler flags or package major upgrades. Use official docs and package registry metadata, then execute a representative integration suite. Record results and unresolved compatibility risks before adopting changes.

References: [FastAPI yield dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/), [Next.js installation](https://nextjs.org/docs/app/getting-started/installation), [Node releases](https://nodejs.org/en/about/previous-releases), [React useOptimistic](https://react.dev/reference/react/useOptimistic), [SQLAlchemy PostgreSQL](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html).
