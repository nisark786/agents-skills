# FastAPI — Validation & Middleware

Prescriptive middleware stack for FastAPI. Covers CORS, security headers, rate limiting, trusted hosts, and input rules.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — API visibility**
> "Is this a public API (called from browsers/mobile) or an internal service (called only by other services)?"

- Public → use `[PUBLIC]` tags (rate limiting, strict CORS, trusted hosts)
- Internal → use `[INTERNAL]` tags (API key auth, relaxed CORS, skip rate limiting)

**Q2 — Rate limiting**
> "Do you need per-IP or per-user rate limiting?"

- Yes → use `[RATELIMIT]` tags (requires Redis)
- No → skip `[RATELIMIT]` tags

**Q3 — Trusted host restriction**
> "Should the API reject requests with unexpected Host headers?"

- Yes → use `[TRUSTEDHOST]` tags
- No → skip `[TRUSTEDHOST]` tags

---

## Step 1 — Add allowed_origins to Settings

In `app/core/config.py`:

```python
from pydantic import field_validator

class Settings(BaseSettings):
    # ...existing fields...

    # [PUBLIC]
    allowed_origins: list[str] = ["http://localhost:3000"]
    allowed_hosts: list[str] = ["localhost", "127.0.0.1"]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v
```

Add to `.env.example`:
```bash
# [PUBLIC] — comma-separated
ALLOWED_ORIGINS=http://localhost:3000,https://app.yourdomain.com
ALLOWED_HOSTS=localhost,api.yourdomain.com
```

---

## Step 2 — Middleware files

Create `app/shared/middleware.py` (extend the file from error-handling.md):

```python
import json
from uuid import uuid4
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

# [RATELIMIT]
import redis.asyncio as aioredis
from app.core.database import get_redis


REQUEST_ID_HEADER = "X-Request-ID"


# --- Always required ---

class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "0"  # modern browsers — disable legacy XSS filter
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        # Only add HSTS for HTTPS responses
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
        return response


# --- [RATELIMIT] Rate limiting ---

_RATE_LIMIT_WINDOW = 60      # seconds
_RATE_LIMIT_MAX = 100        # requests per window per IP
_AUTH_RATE_LIMIT_MAX = 5     # stricter for auth endpoints

# Configure trusted proxy addresses at the ASGI server / ingress.
# request.client.host must be the normalized client identity from that boundary.
from redis.exceptions import RedisError

async def increment_window(redis, key: str, seconds: int) -> int:
    # Redis >= 7: initialize expiry atomically without extending an existing window.
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, seconds, nx=True)
        count, _ = await pipe.execute()
    return int(count)

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        # Configure explicit route classifications at the gateway for production.
        is_auth_endpoint = any(p in {"auth", "login", "token", "refresh"}
                               for p in request.url.path.split("/"))
        limit = _AUTH_RATE_LIMIT_MAX if is_auth_endpoint else _RATE_LIMIT_MAX
        bucket = "auth" if is_auth_endpoint else "global"
        key = f"rate_limit:{bucket}:{client_ip}"
        try:
            redis = await get_redis()
            count = await increment_window(redis, key, _RATE_LIMIT_WINDOW)
        except RedisError:
            # Explicit fail-closed example; use an approved fallback policy for low-risk routes.
            return JSONResponse(status_code=503, content={"detail": "Rate limiter unavailable"})
        if count > limit:
            return JSONResponse(status_code=429, headers={"Retry-After": str(_RATE_LIMIT_WINDOW)},
                                content={"detail": "Too many requests"})
        # Never catch downstream exceptions and invoke the application a second time.
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - count))
        return response
```

---

## Step 3 — Route-level rate limiting with Depends

For fine-grained limits on specific endpoints:

```python
# app/shared/dependencies.py — add:
from fastapi import Depends, HTTPException, Request
import redis.asyncio as aioredis


def rate_limit(max_requests: int, window_seconds: int = 60):
    async def _check(request: Request, redis: aioredis.Redis = Depends(get_redis)):
        client_ip = request.client.host if request.client else "unknown"
        route = request.scope.get("route")
        route_template = getattr(route, "path", "unmatched")
        key = f"route_rl:{route_template}:{client_ip}"
        count = await increment_window(redis, key, window_seconds)
        if count > max_requests:
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "rate_limited",
                    "message": f"Max {max_requests} requests per {window_seconds}s",
                },
            )
    return _check


# Usage on a single endpoint:
@router.post("/auth/login")
async def login(
    data: LoginRequest,
    _: None = Depends(rate_limit(max_requests=5, window_seconds=60)),
):
    ...
```

---

## Step 4 — Register middleware in main.py

Middleware is applied in reverse registration order (last registered = first to run on request).

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware  # [TRUSTEDHOST]
from app.core.config import settings
from app.shared.middleware import (
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
    RateLimitMiddleware,  # [RATELIMIT]
)


def create_app() -> FastAPI:
    app = FastAPI(...)

    # Registration order matters — last registered runs FIRST on incoming request.
    # Desired execution order (request): TrustedHost → Security → RequestID → RateLimit → CORS → handler
    # So register in REVERSE:

    # [PUBLIC] 5. Runs last on request (closest to handler)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
        max_age=600,
    )

    # [RATELIMIT] 4.
    app.add_middleware(RateLimitMiddleware)

    # 3.
    app.add_middleware(RequestIDMiddleware)

    # 2.
    app.add_middleware(SecurityHeadersMiddleware)

    # [TRUSTEDHOST] 1. Runs first — rejects bad Host headers before any processing
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.allowed_hosts,
    )

    return app
```

---

## Step 5 — Input sanitisation rules

**SQL injection — always use bound parameters:**
```python
# WRONG — raw interpolation
await db.execute(text(f"SELECT * FROM users WHERE email = '{email}'"))

# RIGHT — bound parameter
await db.execute(text("SELECT * FROM users WHERE email = :email"), {"email": email})

# BEST — use SQLAlchemy ORM (bound params automatic)
await db.execute(select(User).where(User.email == email))
```

**Null byte stripping — add to Pydantic base schema:**
```python
from pydantic import BaseModel, field_validator


class StrictBaseModel(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def strip_null_bytes(cls, v: object) -> object:
        if isinstance(v, str):
            return v.replace("\x00", "")
        return v
```

Inherit `StrictBaseModel` instead of `BaseModel` for all request schemas.

Place `StrictBaseModel` in `app/shared/schemas.py` and import it in every request schema file. Never define it inline per feature — it must be a single shared definition.

**HTML in string fields:**
- Do NOT strip HTML at input — you lose original content
- Do NOT escape at storage — store raw
- Escape at render time in templates: `{{ value | e }}` (Jinja2) or use React's default JSX escaping

---

## Step 6 — CORS rules

| Scenario | Config |
|---|---|
| Development | `allow_origins=["http://localhost:3000"]` |
| Production | `allow_origins=settings.allowed_origins` (from env) |
| Internal service | `allow_origins=[]` + no CORSMiddleware |
| Public API (no credentials) | `allow_credentials=False`, `allow_origins=["*"]` |

**Rule:** Never combine `allow_origins=["*"]` with `allow_credentials=True`. Browsers will reject it with a CORS error anyway, and it signals misconfigured security.

---

## Step 7 — Request body size limit

FastAPI / Starlette has no built-in body size limit. Add one:

```python
class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_body_size: int = 10 * 1024 * 1024) -> None:  # 10 MB
        super().__init__(app)
        self.max_body_size = max_body_size

    async def dispatch(self, request: Request, call_next) -> Response:
        # Content-Length is advisory — a client can omit or lie. This guard stops honest
        # clients and bots that set the header; it does NOT stop a client that streams
        # without the header. For a hard cap, pair with streaming read or use a WAF/proxy.
        if request.headers.get("content-length"):
            content_length = int(request.headers["content-length"])
            if content_length > self.max_body_size:
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": "payload_too_large",
                            "message": f"Request body exceeds {self.max_body_size // (1024*1024)}MB limit",
                        }
                    },
                )
        return await call_next(request)
```

Register it (add to middleware stack in `create_app`):
```python
app.add_middleware(RequestSizeLimitMiddleware, max_body_size=10 * 1024 * 1024)
```

File upload endpoints have their own limit via `UploadFile` — see `file-uploads.md`.

---

## Anti-patterns

```python
# WRONG — hardcoded origins
allow_origins=["https://myapp.com"]  # in source code, can't change per environment

# WRONG — credentials + wildcard
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)  # avoid this combination

# WRONG — DB call in middleware
class MyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        user = await db.get(...)  # don't — middleware has no request lifecycle
        # Use Depends() in route handlers instead

# WRONG — HSTS on HTTP
response.headers["Strict-Transport-Security"] = "..."  # only valid over HTTPS

# RIGHT — check scheme
if request.url.scheme == "https":
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
```

---

## Checklist

- [ ] `CORSMiddleware` configured with explicit origins from env — not hardcoded, not `"*"` with credentials
- [ ] `SecurityHeadersMiddleware` registered — `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` on all responses
- [ ] HSTS header present only on HTTPS responses
- [ ] `[TRUSTEDHOST]` `TrustedHostMiddleware` configured with production hostname
- [ ] `[RATELIMIT]` Auth endpoints limited to 5 req/min per IP
- [ ] `[RATELIMIT]` Rate limit headers (`X-RateLimit-Limit`, `X-RateLimit-Remaining`) in responses
- [ ] Request schemas inherit `StrictBaseModel` — null bytes stripped
- [ ] No raw string interpolation in SQL queries
- [ ] `RequestSizeLimitMiddleware` registered — 413 on oversized bodies
- [ ] Middleware registration order documented and correct in `create_app`
- [ ] `ALLOWED_ORIGINS` and `ALLOWED_HOSTS` come from environment, not code


## Production verification gate

Trust forwarded headers only at an explicitly configured proxy boundary that strips client-supplied forwarding headers. Test spoofed headers, concurrent counters, Redis failure, and exactly one downstream invocation. Rate limits must combine identity and network controls for sensitive operations. Enforce request limits on streamed bytes at ingress and application boundaries, not Content-Length alone. CORS is not authorization or CSRF protection. Validate allowed origins and cookie-based write requests independently.
