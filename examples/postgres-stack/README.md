# Next.js + FastAPI + PostgreSQL reference

Local integration fixture, not a deployable identity system. PostgreSQL persists tenant membership and items. Fixed demo bearer credentials are deliberately limited to localhost testing. The Next.js server uses a fixed demo principal; replace it with real session verification before any deployment.

From the repository root use a disposable PostgreSQL database named `skills_demo` and set DATABASE_URL. Use Python 3.12 and Node 24. In an isolated environment run

```sh
python -m pip install --require-hashes -r examples/postgres-stack/requirements.lock
python examples/postgres-stack/init_db.py
python examples/postgres-stack/export_openapi.py
python -m uvicorn app:app --app-dir examples/postgres-stack --host 127.0.0.1 --port 8000
```

In another terminal run

```sh
cd examples/postgres-stack/web
npm ci --ignore-scripts
npm run generate
npm run build
npm run dev
```

Open localhost:3000. Keep API_URL unset for local tests. Run `python examples/postgres-stack/check_render.py` from the root against a fresh fixture. It creates two rows and checks tenant visibility in server-rendered HTML. CI checks API integration, schema and generated type drift, strict build and HTML. This fixture omits production identity, migrations and browser interactions. See the compatibility policy for updates.
