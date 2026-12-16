# FastAPI — Routers & Endpoints

Prescriptive patterns for routing, response models, status codes, and OpenAPI docs. Every endpoint in this project follows these rules.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — API versioning?**
> "Do you need `/api/v1/` versioned routing from the start?"

- Yes → use `[VER]` tags
- No → skip `[VER]` tags

**Q2 — Authentication on endpoints?**
> "Are some or all endpoints authenticated?"

- Yes → use `[AUTH]` tags
- No → skip `[AUTH]` tags

---

## Part 1 — Router organisation

### One router per feature

```python
# app/features/posts/router.py
from fastapi import APIRouter
from app.shared.dependencies import CurrentUser, DbSession  # [AUTH]

router = APIRouter(
    prefix="/posts",
    tags=["posts"],
    responses={
        401: {"description": "Not authenticated"},   # [AUTH]
        403: {"description": "Not authorised"},       # [AUTH]
        404: {"description": "Not found"},
    },
)
```

**Rule:** Set `prefix`, `tags`, and shared `responses` on the router — not on every endpoint. Endpoints only override when they differ from the router default.

### Register all routers in main.py

```python
# app/main.py
from app.features.users.router import router as users_router
from app.features.posts.router import router as posts_router
from app.features.auth.router import router as auth_router

def create_app() -> FastAPI:
    app = FastAPI(...)

# Each feature router owns its resource prefix (/posts etc.) exactly once.
    for feature in (auth_router, users_router, posts_router):
        app.include_router(feature, prefix="/api/v1")  # omit prefix for unversioned routes

    return app
```

### Barrel exports

```python
# app/features/posts/__init__.py
from app.features.posts.router import router  # noqa: F401
```

Then in main.py:
```python
from app.features.posts import router as posts_router
```

### [VER] Versioned routing — handling v2

When v2 arrives, do NOT modify v1. Create a parallel package:

```
app/
  features/
    users/
      v1/
        router.py   ← original
        service.py
      v2/
        router.py   ← new version
        service.py
```

```python
from app.features.users.v1.router import router as users_v1_router
from app.features.users.v2.router import router as users_v2_router

app.include_router(users_v1_router, prefix="/api/v1")
app.include_router(users_v2_router, prefix="/api/v2")
```

---

## Part 2 — Response models

For JSON routes declare an explicit output DTO via response_model or return annotation. For empty 204, streaming and file responses document the actual media type and status. Here ServiceDep means an authenticated service bound to a verified principal. Each method checks its operation and tenant scope.

```python
# WRONG — leaks hashed_password, internal fields
@router.get("/{user_id}")
async def get_user(user_id: uuid.UUID, db: DbSession):
    return await db.get(User, user_id)  # returns ORM object directly

# RIGHT
@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: uuid.UUID, service: ServiceDep):
    return await service.get_user(user_id)
```

### PATCH — apply only allowed fields supplied by the caller

Use `data.model_dump(exclude_unset=True)` in the service and an explicit writable-field allowlist. Decide whether explicit null clears the field. Response serialization settings do not limit writes.

```python
@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    service: ServiceDep,
):
    return await service.update_user(user_id, data)
```

### DELETE — 204 No Content

```python
from fastapi import Response

@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: uuid.UUID, service: ServiceDep) -> Response:
    await service.delete_user(user_id)
    return Response(status_code=204)
```

### Async operations — 202 Accepted

```python
from app.features.exports.schema import ExportJobResponse

@router.post("/export", response_model=ExportJobResponse, status_code=202)
async def start_export(service: ServiceDep) -> ExportJobResponse:
    job = await service.start_export()
    return job  # client polls GET /export/{job_id} for status
```

---

## Part 3 — Status codes

| Method | Success code | Notes |
|--------|-------------|-------|
| GET | 200 | |
| POST | 201 | Use `status_code=201` on the decorator |
| PATCH / PUT | 200 | |
| DELETE | 204 | No response body, `response_model` omitted |
| Long-running POST | 202 | Return job ID, client polls for completion |

---

## Part 4 — Path and query parameters

### Path parameters

```python
import uuid
from fastapi import Path

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    service: ServiceDep,
    user_id: uuid.UUID = Path(
        ...,
        title="User ID",
        description="UUID of the user to retrieve",
        example="550e8400-e29b-41d4-a716-446655440000",
    ),
):
    return await service.get_user(user_id)
```

Match path variables to function parameters and declared identifier types. For UUIDs use `uuid.UUID`. A parsed identifier does not confer access.

### Query parameters

```python
from enum import Enum
from fastapi import Query

class PostStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


@router.get("/", response_model=PostList)
async def list_posts(
    service: ServiceDep,
    pagination: Pagination,
    status: PostStatus | None = Query(None, description="Filter by status"),
    search: str | None = Query(None, min_length=1, max_length=100),
    sort_by: str = Query("created_at", pattern="^(created_at|updated_at|title)$"),
):
    return await service.list_posts(pagination, status=status, search=search, sort_by=sort_by)
```

### Filtering with query params — the right pattern

Collect optional query params into a filter schema rather than individual params for more than 3 filters:

```python
from pydantic import BaseModel, Field

class PostFilters(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    status: PostStatus | None = None
    author_id: uuid.UUID | None = None
    tag: str | None = None
    created_after: datetime | None = None

    model_config = {"extra": "forbid"}  # reject unknown filter params


@router.get("/", response_model=PostList)
async def list_posts(
    filters: Annotated[PostFilters, Query()],  # Query() spreads model fields as query params
    service: ServiceDep,
):
    return await service.list_posts(filters)
```

---

## Part 5 — Request body patterns

### Standard JSON body

```python
@router.post("/", response_model=PostResponse, status_code=201)
async def create_post(data: PostCreate, service: ServiceDep):
    return await service.create_post(data)
```

### Single-field body — use Body(embed=True)

```python
from fastapi import Body

@router.post("/{post_id}/publish", response_model=PostResponse)
async def publish_post(
    service: ServiceDep,
    post_id: uuid.UUID,
    publish_at: datetime | None = Body(None, embed=True, description="Schedule time (UTC)"),
):
    return await service.publish_post(post_id, publish_at)
```

### File + metadata together — Form + UploadFile

```python
from fastapi import Form, UploadFile, File

@router.post("/", response_model=DocumentResponse, status_code=201)
async def upload_document(
    service: ServiceDep,
    title: str = Form(..., min_length=1, max_length=255),
    description: str | None = Form(None),
    file: UploadFile = File(..., description="PDF or DOCX only"),
):
    return await service.upload_document(title, description, file)
```

**Rule:** You cannot mix JSON body and `UploadFile` in the same endpoint. Use `Form()` for all non-file fields when the endpoint handles file uploads.

---

## Part 6 — OpenAPI documentation

### Every endpoint gets summary + description

```python
@router.get(
    "/",
    response_model=PostList,
    summary="List posts",
    description="Returns a paginated list of posts. Filter by status, author, or tag.",
)
async def list_posts(service: ServiceDep):
    ...
```

### Deprecating endpoints

```python
@router.get(
    "/legacy-search",
    response_model=SearchResponse,
    deprecated=True,
    summary="[Deprecated] Search posts — use /posts?search= instead",
)
async def legacy_search(q: str):
    ...
```

### Response examples in OpenAPI

```python
from fastapi.responses import JSONResponse

@router.post(
    "/",
    response_model=PostResponse,
    status_code=201,
    responses={
        201: {
            "description": "Post created",
            "content": {
                "application/json": {
                    "example": {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "title": "My first post",
                        "status": "draft",
                    }
                }
            },
        },
        409: {"description": "Post with this slug already exists"},
    },
)
async def create_post(data: PostCreate, service: ServiceDep):
    ...
```

### Tag grouping in main.py

```python
app = FastAPI(
    openapi_tags=[
        {"name": "auth", "description": "Authentication and session management"},
        {"name": "users", "description": "User account management"},
        {"name": "posts", "description": "Post CRUD and publishing workflow"},
    ]
)
```

---

## Part 7 — Posts router with authenticated service

The service stores the verified actor as a request-local input. Resolve current membership and the operation grant per method, including list and get. Bind the grant to every query, mutation and count using [scoped data access](crud-patterns.md). Only accept a client-selected tenant after checking membership. Do not infer tenant administration from a global role.

```python
# app/features/posts/router.py
import uuid
from datetime import datetime
from typing import Annotated
from fastapi import APIRouter, Depends, Query, Path, Body, Response, status
from app.shared.dependencies import CurrentUser, DbSession, Pagination  # [AUTH]
from app.features.posts.repository import PostRepository
from app.features.posts.service import PostService
from app.features.posts.schema import (
    PostCreate, PostUpdate, PostResponse, PostList, PostStatus,
)

router = APIRouter(
    prefix="/posts",
    tags=["posts"],
    responses={404: {"description": "Post not found"}},
)


def get_service(db: DbSession, actor: CurrentUser) -> PostService:
    return PostService(PostRepository(db), actor=actor)


ServiceDep = Annotated[PostService, Depends(get_service)]


@router.get(
    "/",
    response_model=PostList,
    summary="List posts",
    description="Paginated post list, optionally filtered by status.",
)
async def list_posts(
    service: ServiceDep,
    pagination: Pagination,
    status_filter: PostStatus | None = Query(None, alias="status"),
):
    return await service.list_posts(pagination, status=status_filter)


@router.get(
    "/{post_id}",
    response_model=PostResponse,
    summary="Get post",
)
async def get_post(
    service: ServiceDep,
    post_id: uuid.UUID = Path(..., description="Post UUID"),
):
    return await service.get_post(post_id)


@router.post(
    "/",
    response_model=PostResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create post",
)
async def create_post(
    data: PostCreate,
    service: ServiceDep,
):
    return await service.create_post(data)


@router.patch(
    "/{post_id}",
    response_model=PostResponse,
    summary="Update post",
)
async def update_post(
    post_id: uuid.UUID,
    data: PostUpdate,
    service: ServiceDep,
):
    return await service.update_post(post_id, data)


@router.delete(
    "/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete post",
)
async def delete_post(
    post_id: uuid.UUID,
    service: ServiceDep,
) -> Response:
    await service.delete_post(post_id)
    return Response(status_code=204)


@router.post(
    "/{post_id}/publish",
    response_model=PostResponse,
    summary="Publish post",
    description="Transitions a draft post to published status.",
)
async def publish_post(
    post_id: uuid.UUID,
    service: ServiceDep,
    schedule_at: datetime | None = Body(None, embed=True),
):
    return await service.publish_post(post_id, schedule_at=schedule_at)
```

---

## Anti-patterns

```python
# WRONG — business logic in router
@router.post("/")
async def create_post(data: PostCreate, db: DbSession):
    if await db.execute(select(Post).where(Post.slug == data.slug)):
        raise HTTPException(409, "Slug exists")
    post = Post(**data.model_dump())
    db.add(post)
    await db.commit()
    return post  # leaks ORM object

# RIGHT — router calls service, service returns schema
@router.post("/", response_model=PostResponse, status_code=201)
async def create_post(data: PostCreate, service: ServiceDep):
    return await service.create_post(data)

# WRONG — no response_model
@router.get("/{user_id}")
async def get_user(user_id: uuid.UUID, db: DbSession) -> dict:
    user = await db.get(User, user_id)
    return user.__dict__  # leaks _sa_instance_state, hashed_password, etc.

# WRONG — raw str/int path params for UUIDs
@router.get("/{user_id}")
async def get_user(user_id: str):  # no validation, injection risk
    ...
```

---

## Checklist

- [ ] JSON output schema or documented non-JSON response matches runtime
- [ ] Every endpoint has `summary=` for clean OpenAPI docs
- [ ] UUID path params typed as `uuid.UUID` — not `str`
- [ ] POST uses 201 for creation, 202 for accepted work or the documented operation status
- [ ] 204 responses return no body. Document any alternate delete response
- [ ] All routers registered in `main.py` with correct prefix and tags
- [ ] `[VER]` All routers prefixed with `/api/v1`
- [ ] No business logic in route handlers — service layer only
- [ ] `Form()` used (not JSON body) on any endpoint with `UploadFile`
- [ ] Deprecated endpoints marked with `deprecated=True`
