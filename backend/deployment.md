# FastAPI — Deployment & CI

Prescriptive deployment guide. Run the **Intake** first — answers drive which steps apply.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Deployment target**
> "Where will this service be deployed?"

- Docker on a VPS (DigitalOcean, Hetzner, Linode) → use `DOCKER` + `VPS` tags
- Railway or Render → use `DOCKER` + `PAAS` tags (no docker-compose needed)
- AWS ECS / Fargate → use `DOCKER` + `ECS` tags
- GCP Cloud Run → use `DOCKER` + `CLOUDRUN` tags
- Serverless (AWS Lambda) → use `SERVERLESS` tags

**Q2 — CI provider**
> "What CI/CD system do you use?"

- GitHub Actions → use `GHA` tags
- GitLab CI → use `GITLAB` tags (patterns are equivalent; adapt YAML syntax)

**Q3 — Container registry**
> "Where will Docker images be stored?"

- GitHub Container Registry (GHCR) → use `GHCR` tags (free for public, included with Actions)
- AWS ECR → use `ECR` tags
- Docker Hub → use `DOCKERHUB` tags

---

## Step 1 — Dockerfile (multi-stage) [DOCKER]

```dockerfile
# Build stage — install dependencies
FROM python:3.13-slim AS builder
WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv

# Install deps first (layer cache — only re-runs if pyproject.toml changes)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Production stage — minimal image
FROM python:3.13-slim AS runner
WORKDIR /app

# Non-root user — never run as root in production
RUN addgroup --system app && adduser --system --ingroup app app

# Copy only the virtualenv from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY app/ ./app/
COPY migrations/ ./migrations/
COPY alembic.ini ./

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

USER app
EXPOSE 8000

# Health check using stdlib — no curl needed in slim image
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

**Rule:** Never use `latest` as a base image tag. Pin to `python:3.13-slim`. Never copy `.env` into the image.

### Worker count

```dockerfile
# For CPU-bound work (data processing), scale workers to CPU count:
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers $(($(nproc) * 2 + 1))"]

# For I/O-bound work (most APIs), 2 workers is sufficient:
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

---

## Step 2 — Health check endpoint

The `/health` endpoint is called by load balancers, Kubernetes, ECS, Railway, and the Docker HEALTHCHECK. It must check every critical dependency.

```python
# In app/main.py — after create_app():
from fastapi.responses import JSONResponse
from sqlalchemy import text

@app.get("/health", include_in_schema=False)
async def health(db: DbSession) -> JSONResponse:
    checks: dict[str, bool] = {}

    # [PG] Database
    try:
        await db.execute(text("SELECT 1"))
        checks["db"] = True
    except Exception:
        checks["db"] = False

    # [REDIS]
    try:
        from app.core.database import get_redis
        r = await get_redis()
        await r.ping()
        checks["redis"] = True
    except Exception:
        checks["redis"] = False

    healthy = all(checks.values())
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ok" if healthy else "degraded", **checks},
    )
```

**Rule:** Return `503` when any critical dependency is down. Load balancers remove the instance from rotation on `503` — this prevents routing traffic to a broken instance.

---

## Step 3 — GitHub Actions CI [GHA]

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest

    services:
      postgres:   # [PG]
        image: postgres:16-alpine
        env:
          POSTGRES_USER: testuser
          POSTGRES_PASSWORD: testpass
          POSTGRES_DB: test_db
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 5432:5432

      redis:   # [REDIS]
        image: redis:7-alpine
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 5s
          --health-timeout 3s
          --health-retries 5
        ports:
          - 6379:6379

    steps:
      - uses: actions/checkout@v4

      - uses: astral-sh/setup-uv@v4
        with:
          python-version: "3.13"
          enable-cache: true

      - name: Install dependencies
        run: uv sync --frozen

      - name: Lint
        run: uv run ruff check app/

      - name: Format check
        run: uv run ruff format --check app/

      - name: Type check
        run: uv run mypy app/

      - name: Run migrations   # [PG]
        run: uv run alembic upgrade head
        env:
          DATABASE_URL: postgresql+asyncpg://testuser:testpass@localhost:5432/test_db

      - name: Test
        run: uv run pytest --cov=app --cov-report=xml --cov-fail-under=80
        env:
          DATABASE_URL: postgresql+asyncpg://testuser:testpass@localhost:5432/test_db
          REDIS_URL: redis://localhost:6379/0   # [REDIS]
          SECRET_KEY: ci-test-secret-key-not-for-production
          ENVIRONMENT: development

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          token: ${{ secrets.CODECOV_TOKEN }}
        if: always()
```

---

## Step 4 — Docker build and push [GHA + GHCR]

```yaml
  build:
    name: Build & Push Image
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main' && github.event_name == 'push'
    permissions:
      contents: read
      packages: write

    outputs:
      image_tag: ${{ steps.meta.outputs.version }}

    steps:
      - uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3

      - name: Log in to GHCR   # [GHCR]
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: ghcr.io/${{ github.repository }}
          tags: |
            type=sha,prefix=sha-
            type=ref,event=branch
            type=semver,pattern={{version}}

      - name: Build and push
        uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

**Rule:** Never tag production images with `latest`. Always use the git SHA (`sha-abc1234`) so every deployment is traceable and rollback is possible.

---

## Step 5 — Database migrations in deployment

**Rule:** Never run `alembic upgrade head` inside the application startup (`lifespan`). Multiple instances starting simultaneously will race and may apply the same migration twice or corrupt state.

### Correct migration strategy

```yaml
# In your deploy job — run BEFORE starting new instances:
  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Run migrations
        run: |
          docker run --rm \
            --env DATABASE_URL=${{ secrets.DATABASE_URL }} \
            ghcr.io/${{ github.repository }}:sha-${{ github.sha }} \
            uv run alembic upgrade head
```

For Railway/Render: add a "pre-deploy" command:
```
uv run alembic upgrade head
```

For AWS ECS: use an ECS run-task as a migration step in your pipeline.

---

## Step 6 — Environment and secrets

### Local development

```bash
# .env — gitignored, never committed
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/mydb
SECRET_KEY=local-dev-only-key
ENVIRONMENT=development
```

```bash
# .env.example — committed, documents all required vars
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/mydb
SECRET_KEY=generate-with-openssl-rand-hex-32
ENVIRONMENT=development
```

### CI secrets

Store in GitHub Actions → Repository → Settings → Secrets and variables:
- `DATABASE_URL` — production DB (for migration step only)
- `SECRET_KEY` — application secret
- `CODECOV_TOKEN` — coverage upload

### Production [VPS] [ECS] [CLOUDRUN]

Never pass secrets as Docker build args or bake into the image.

```bash
# [VPS] — docker run with env file (kept on server, never in repo):
docker run --env-file /etc/myapp/.env ghcr.io/org/myapp:sha-abc1234

# [ECS] — inject from AWS SSM Parameter Store:
# Define in task definition as valueFrom: "arn:aws:ssm:..."

# [CLOUDRUN] — inject from GCP Secret Manager:
# gcloud run deploy --set-secrets DATABASE_URL=projects/myproject/secrets/db-url:latest

# [PAAS] Railway/Render — set via dashboard, never committed
```

---

## Step 7 — Rollback strategy

```bash
# Rollback application: redeploy the previous image tag
docker pull ghcr.io/org/myapp:sha-abc1233   # previous SHA
docker stop myapp && docker run ... ghcr.io/org/myapp:sha-abc1233

# [PG] Rollback database migration (one step):
uv run alembic downgrade -1

# Test downgrade in staging BEFORE every production deploy
uv run alembic downgrade -1
uv run alembic upgrade head   # verify round-trip works
```

**Rule:** Every migration must have a working `downgrade()`. Never use `pass` as the downgrade. Test the round-trip in staging before production.

---

## Step 8 — VPS deployment with Docker Compose [VPS]

```yaml
# docker-compose.prod.yml — on the server, NOT in git
services:
  api:
    image: ghcr.io/org/myapp:sha-abc1234   # pinned SHA
    restart: unless-stopped
    env_file: /etc/myapp/.env
    ports:
      - "127.0.0.1:8000:8000"   # only expose to localhost — nginx proxies
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
      interval: 30s
      timeout: 10s
      retries: 3

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    volumes:
      - postgres_data:/var/lib/postgresql/data
    env_file: /etc/myapp/.env
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $POSTGRES_USER"]
      interval: 10s
      retries: 5

  redis:   # [REDIS]
    image: redis:7-alpine
    restart: unless-stopped
    volumes:
      - redis_data:/data
    command: redis-server --appendonly yes

volumes:
  postgres_data:
  redis_data:
```

```nginx
# /etc/nginx/sites-available/myapp
server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## Step 9 — Railway / Render deployment [PAAS]

No docker-compose needed. The platform manages DB and Redis as managed services.

```
# railway.toml or render.yaml
[build]
  command = "docker build ."

[deploy]
  startCommand = "uvicorn app.main:app --host 0.0.0.0 --port $PORT"
  preDeployCommand = "uv run alembic upgrade head"
  healthcheckPath = "/health"
  healthcheckTimeout = 300
```

Set environment variables in the dashboard:
- `DATABASE_URL` → provided by Railway/Render's Postgres plugin
- `REDIS_URL` → provided by Railway/Render's Redis plugin
- `SECRET_KEY` → generate and paste: `openssl rand -hex 32`

---

## Step 10 — Serverless deployment [SERVERLESS]

```bash
uv add mangum
```

```python
# app/main.py — add after create_app():
from mangum import Mangum
app = create_app()
handler = Mangum(app, lifespan="off")  # Lambda manages lifecycle
```

```yaml
# AWS SAM template.yaml snippet:
Resources:
  MyApi:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.main.handler
      Runtime: python3.13
      Environment:
        Variables:
          DATABASE_URL: !Sub "{{resolve:ssm:/myapp/database_url}}"
      Events:
        Api:
          Type: HttpApi
```

**Warning:** Cold starts on Lambda with SQLAlchemy are ~1–2s. Use provisioned concurrency for latency-sensitive endpoints. Consider RDS Proxy to manage connection pooling across Lambda instances.

---

## Anti-patterns

| Wrong | Right |
|-------|-------|
| `latest` tag in production | Pin to git SHA (`sha-abc1234`) |
| Run migrations in app startup | Run as pre-deploy step |
| Run container as root | `adduser --system --group app` |
| Secrets in Dockerfile or build args | Inject at runtime via env/secrets manager |
| Delete applied migrations | Mark as deprecated, keep the file |
| `HEALTHCHECK` using `curl` on slim image | Use `python -c "urllib.request..."` |
| Copy `.env` into image | `.env` is gitignored AND dockerignored |
| `uv sync` without `--frozen` in CI | `uv sync --frozen` — reproducible builds |

---

## Checklist

- [ ] Dockerfile uses multi-stage build — dev deps not in production image
- [ ] Container runs as non-root user
- [ ] `HEALTHCHECK` verified — returns `200` when healthy, `503` when DB is down
- [ ] `.env` in both `.gitignore` and `.dockerignore`
- [ ] `.env.example` committed with all required variable names
- [ ] `[GHA]` CI runs lint, type check, and tests on every push
- [ ] `[GHA]` Tests use service containers for Postgres and Redis
- [ ] `[GHCR]` Images tagged with git SHA — never `latest`
- [ ] `[PG]` Migrations run as a pre-deploy step, not at startup
- [ ] `[PG]` `alembic downgrade -1` tested in staging
- [ ] All secrets injected at runtime — not baked into image
- [ ] `/health` returns `503` when DB is unreachable
- [ ] `[VPS]` Nginx or Caddy proxies to `127.0.0.1:8000` — not `0.0.0.0`
- [ ] `uv run ruff check app/` — zero errors
- [ ] `uv run mypy app/` — zero errors

## Production release gate

Use expand-contract schema changes compatible with old and new app versions; run migrations once with a separate least-privilege role and lock/statement timeout. Rehearse restore and rollback; destructive data migrations need explicit approval. Pin third-party GitHub Actions to verified full commit SHAs and images to reviewed digests; use OIDC short-lived deployment credentials, scoped workflow permissions, SBOM, vulnerability scanning and signed provenance as appropriate. Distinguish liveness/readiness/startup, implement graceful drain and validate canary/rollback via SLOs. Do not report release success without evidence.
