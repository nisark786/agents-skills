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

## Fixture matrix and refresh procedure

The December 16, 2026 local reference run used Linux x86-64, Python 3.12, Node 24, Next.js 16.5.2, React 19.3.1, FastAPI 0.168.1, Starlette 1.10.0, Pydantic 2.14.4, psycopg 3.3.10 and PostgreSQL 16.2 in an isolated fixture. This records a test environment. Production requires maintained patch releases. Compatibility with other targets, async drivers or preview features needs separate verification.

For each example directory update reviewed direct requirements, then from repository root run `uv pip compile examples/NAME/requirements.txt --generate-hashes -o examples/NAME/requirements.lock` with Python 3.12 on Linux. Review every transitive change. Install with `pip install --require-hashes -r examples/NAME/requirements.lock` in a clean environment. In the web fixture use npm to update selected dependencies and lock, then `npm ci --ignore-scripts`, audit and build. Regenerate OpenAPI and TypeScript together. Review breaking changes before accepting snapshot changes. Recheck on dependency changes and security notices.

Verify live docs for [React refs](https://react.dev/reference/react/forwardRef), [Zod 4](https://zod.dev/v4/changelog), [Next caching](https://nextjs.org/docs/app/api-reference/functions/cacheLife) and [FastAPI lifecycle](https://fastapi.tiangolo.com/advanced/advanced-dependencies/).

## Rechecking the skill examples

Run `python3 -m unittest discover -s tests` to parse Python reference blocks and check router parameter names, package layouts, links and behavioral scoring. Syntax parsing does not resolve application-specific imports. Install the locked web dependencies with `npm ci --ignore-scripts` in `examples/postgres-stack/web`, then run `python3 scripts/check_actions.py` from the root. It strictly typechecks the Server Action guide and selected Next.js boundary and readiness examples with typed declarations for the application session and API adapters. These declarations are test interfaces, not production implementations. Illustrative fragments elsewhere need their own project context.
