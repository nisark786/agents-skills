# Runnable full-stack teaching reference

A small FastAPI API and same-origin browser UI demonstrate a vertical feature, shared errors and resource ownership. This is intentionally NOT a production identity service, Next.js implementation, durable database or deployment template. Fixed demonstration bearer tokens and in-memory data are for local testing only. Never expose this server publicly or reuse these credentials. Production implementations must replace the identity/data adapters and follow the skill contracts.

From repository root (Python 3.12+ and Node 22+):

```sh
python -m pip install --require-hashes -r examples/fullstack/requirements.lock
python -m uvicorn examples.fullstack.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Run API tests with python -m unittest discover -s examples/fullstack/tests -v and frontend parser tests with node --test examples/fullstack/tests/client.test.mjs. The UI uses an in-memory demo credential only. OpenAPI is served at /openapi.json. The reference does not establish generated TypeScript drift checks, real DB migrations, browser E2E, payment correctness, session lifecycle or production security.
