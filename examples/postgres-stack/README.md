# Next.js + FastAPI + PostgreSQL reference

Local integration fixture, not a deployable identity system. PostgreSQL persists tenant membership and items. Fixed demo bearer credentials are deliberately limited to localhost testing. The Next.js server uses a fixed demo principal; replace it with real session verification before any deployment.

Start PostgreSQL (local Docker, disposable test database), then set DATABASE_URL to its connection string. Install the Python dependencies and run python -m examples.postgres_stack only if you have adapted the folder name; the actual supported command is:

    python -m uvicorn app:app --app-dir examples/postgres-stack --host 127.0.0.1 --port 8000

Initialize with python examples/postgres-stack/init_db.py (explicit local-only reset, refuses non-demo database names). From web/ run npm install then npm run dev. Open localhost:3000. API_URL defaults to http://127.0.0.1:8000. CI runs backend integration tests against a disposable PostgreSQL service and builds the Next.js app. The frontend is a read-only server-rendered view; no production sign-in, CSRF/session flow, real migrations, browser E2E or load test is claimed. Dependency manifests pin direct versions; generate and review complete locks using the actual package managers before release.
