# FastAPI — Error Handling

Prescriptive error handling for FastAPI. Every endpoint returns the same error envelope. Services raise typed exceptions. Routers never catch.

---

## Intake — no branching questions

This skill applies to all FastAPI projects regardless of service shape. All steps are required.

---

## Step 1 — Install structlog

```bash
uv add structlog
```

---

## Step 2 — Shared exception hierarchy

Create `app/shared/exceptions.py`:

```python

class AppException(Exception):
    def __init__(self, code: str, message: str, status_code: int = 500, field: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.field = field


class NotFoundError(AppException):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code=code, message=message, status_code=404, field=field)


class ConflictError(AppException):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code=code, message=message, status_code=409, field=field)


class UnauthorizedError(AppException):
    def __init__(self, code: str = "unauthorized", message: str = "Authentication required") -> None:
        super().__init__(code=code, message=message, status_code=401)


class ForbiddenError(AppException):
    def __init__(self, code: str = "forbidden", message: str = "Insufficient permissions") -> None:
        super().__init__(code=code, message=message, status_code=403)


class ValidationAppError(AppException):
    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(code=code, message=message, status_code=422, field=field)


class ExternalServiceError(AppException):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code=code, message=message, status_code=502)
```

**Rule:** Services and repositories raise these exceptions. Never raise `HTTPException` from service or repository layer — that is an HTTP concern only.

---

## Step 3 — Structured error response schema

Add to `app/shared/exceptions.py`:

```python
from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    field: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
    request_id: str
```

The canonical application error envelope is shown below. Register handlers for domain errors, request validation, Starlette HTTPException (including 404/405), and unexpected errors; preserve security-relevant headers and normalize gateway errors at the client boundary:
```json
{
  "error": {
    "code": "user_not_found",
    "message": "User with this ID does not exist",
    "field": null
  },
  "request_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

Validation errors include `field`:
```json
{
  "error": {
    "code": "validation_error",
    "message": "value is not a valid email address",
    "field": "email"
  },
  "request_id": "..."
}
```

---

## Step 4 — Request ID middleware

Create `app/shared/middleware.py`:

```python
from uuid import uuid4
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


REQUEST_ID_HEADER = "X-Request-ID"


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid4())  # alternatively accept only a validated trusted-ingress ID
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
```

---

## Step 5 — Configure structlog

Create `app/core/logging.py`:

```python
import logging
import sys
import structlog


def configure_logging(debug: bool = False) -> None:
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    if debug:
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.processors.ExceptionRenderer(),
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.DEBUG if debug else logging.INFO
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(sys.stdout),
        cache_logger_on_first_use=True,
    )
```

Usage throughout the codebase:
```python
import structlog

logger = structlog.get_logger()

# Bind request_id once per request via contextvars — available on all subsequent log calls
structlog.contextvars.bind_contextvars(request_id=request.state.request_id)

logger.info("user_created", user_id=str(user.id), email=user.email)
logger.error("db_connection_failed", exc_info=True)
```

**Rule:** Never log `password`, `hashed_password`, `token`, `secret`, `credit_card`, or any PII directly. Log IDs, not values.

---

## Step 6 — Global exception handlers

Create `app/shared/exception_handlers.py`:

```python
import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.shared.exceptions import AppException, ErrorDetail, ErrorResponse

logger = structlog.get_logger()


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    structlog.contextvars.bind_contextvars(request_id=_request_id(request))
    if exc.status_code >= 500:
        logger.error(
            "app_exception",
            code=exc.code,
            path=request.url.path,
        )
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=ErrorDetail(code=exc.code, message=exc.message if exc.status_code < 500 else "Unexpected error", field=exc.field if exc.status_code < 500 else None),
            request_id=_request_id(request),
        ).model_dump(),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(loc) for loc in first_error.get("loc", [])[1:]) or None
    message = "Invalid input"  # never echo raw validator messages or submitted values
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(
            error=ErrorDetail(code="validation_error", message=message, field=field),
            request_id=_request_id(request),
        ).model_dump(),
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    messages = {
        400: ("bad_request", "Invalid request"),
        401: ("unauthorized", "Authentication required"),
        403: ("forbidden", "Access denied"),
        404: ("not_found", "Resource not found"),
        405: ("method_not_allowed", "Method not allowed"),
        409: ("conflict", "Request conflicts with current state"),
        429: ("rate_limited", "Too many requests"),
    }
    code, message = messages.get(exc.status_code, ("http_error", "Request failed"))
    headers = dict(exc.headers or {})
    headers["X-Request-ID"] = _request_id(request)
    return JSONResponse(status_code=exc.status_code, headers=headers,
        content=ErrorResponse(error=ErrorDetail(code=code, message=message),
                              request_id=_request_id(request)).model_dump())


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    structlog.contextvars.bind_contextvars(request_id=_request_id(request))
    logger.error(
        "unhandled_exception",
        exc_info=True,
        path=request.url.path,
        method=request.method,
    )
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error=ErrorDetail(
                code="internal_error",
                message="An unexpected error occurred. Please try again.",
            ),
            request_id=_request_id(request),
        ).model_dump(),
    )
```

---

## Step 7 — Register in main.py

```python
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.shared.exceptions import AppException
from app.shared.exception_handlers import (
    app_exception_handler,
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from app.shared.middleware import RequestIDMiddleware
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    app = FastAPI(...)

    # Middleware — register before exception handlers
    app.add_middleware(RequestIDMiddleware)

    # Exception handlers — most specific first
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    return app
```

Call `configure_logging(debug=settings.debug)` inside the `lifespan` startup block.

---

## Step 8 — Service and repository usage

**Repository** — raise on not found:
```python
async def get_by_id(self, user_id: uuid.UUID) -> User:
    result = await self._db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundError("user_not_found", "User not found")
    return user
```

**Service** — raise on conflict:
```python
async def create_user(self, data: UserCreate) -> UserResponse:
    existing = await self._repo.get_by_email(data.email)
    if existing:
        raise ConflictError("email_taken", "Email already registered", field="email")
    # ...
```

**External service call** — wrap and re-raise:
```python
async def charge_card(self, amount: int, token: str) -> str:
    try:
        result = await stripe.PaymentIntent.create_async(amount=amount, source=token)
        return result.id
    except stripe.StripeError as exc:
        logger.error("stripe_error", exc_info=True, amount=amount)
        raise ExternalServiceError("payment_failed", "Payment processing failed") from exc
```

**Router** — no try/except:
```python
@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: uuid.UUID, service: ServiceDep):
    return await service.get_user(user_id)  # raises NotFoundError → 404 automatically
```

---

## Step 9 — HTTP 422 vs AppException validation errors

| Scenario | Use |
|---|---|
| Pydantic field validation (bad type, format) | `RequestValidationError` — handled automatically |
| Business rule violation ("email taken") | `ConflictError` with `field="email"` |
| Cross-field validation | `ValidationAppError` from service layer |
| Missing auth | `UnauthorizedError` |
| Wrong permissions | `ForbiddenError` |

---

## Anti-patterns

```python
# WRONG — HTTPException from service layer
async def create_user(self, data: UserCreate):
    raise HTTPException(status_code=409, detail="Email taken")  # HTTP concern in business logic

# WRONG — swallowed exception
try:
    await repo.delete(user)
except Exception:
    pass  # silent failure

# WRONG — 200 with error in body
return {"success": False, "error": "User not found"}  # client can't use status code

# WRONG — leaking internals in 500
return JSONResponse(status_code=500, content={"detail": str(exc)})  # may expose stack trace / SQL

# RIGHT — typed exception, router untouched
async def delete_user(self, user_id: uuid.UUID) -> None:
    user = await self._repo.get_by_id(user_id)  # raises NotFoundError if missing
    await self._repo.delete(user)
```

---

## Checklist

- [ ] All services raise `AppException` subclasses — zero `HTTPException` raises in service/repository layer
- [ ] `RequestIDMiddleware` registered — `X-Request-ID` present on all responses
- [ ] `app_exception_handler`, `validation_exception_handler`, `unhandled_exception_handler` all registered
- [ ] 500 responses never include stack traces or internal error messages
- [ ] structlog configured for JSON output in production, dev renderer in development
- [ ] No sensitive fields (password, token, PII) appear in log output
- [ ] `GET /nonexistent` returns `{"error": {"code": "...", "message": "..."}, "request_id": "..."}` with 404
- [ ] `POST` with invalid body returns 422 with `field` populated
- [ ] Unhandled `Exception` returns 500 with generic message, full traceback in logs only


## Full-stack contract gate

Follow [the canonical API contract](../docs/api-contract.md). Do not expose raw validation input or exception text; preserve WWW-Authenticate and Retry-After where applicable. Generate or validate request IDs at a trusted boundary. Test HTTPException and routing errors as well as domain errors; verify all handlers with actual requests before claiming uniform responses. For no-body HTTP statuses, preserve protocol semantics instead of emitting a JSON body. Ensure the outer error boundary adds the same request ID header even when middleware unwinds.
