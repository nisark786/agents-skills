# FastAPI — CRUD Patterns

Prescriptive patterns for database create/read/update/delete operations. Run the **Intake** first.

---

## Intake — ask the user before starting

**Q1 — Database ORM**
> "Are you using PostgreSQL with SQLAlchemy 2.0 async, or MongoDB with Beanie?"

- PostgreSQL → use `[PG]` tags below
- MongoDB → use `[MONGO]` tags below

**Q2 — Soft delete**
> "Do any models need soft delete (recoverable, audit trail) rather than hard delete?"

- Yes → use `[SOFT]` tags
- No → use hard delete everywhere

---

## Part 1 — [PG] Generic async repository base

Place in `app/shared/repository.py`. All feature repositories inherit from this.

```python
import uuid
from typing import Any, Generic, TypeVar
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.shared.base_model import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, record_id: uuid.UUID) -> ModelT | None:
        result = await self._db.execute(
            select(self.model).where(self.model.id == record_id)
        )
        return result.scalar_one_or_none()

    async def get_or_404(self, record_id: uuid.UUID) -> ModelT:
        from fastapi import HTTPException, status
        instance = await self.get_by_id(record_id)
        if instance is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{self.model.__name__} not found",
            )
        return instance

    async def list(
        self,
        page: int = 1,
        page_size: int = 20,
        order_by=None,
    ) -> tuple[list[ModelT], int]:
        order = order_by if order_by is not None else self.model.created_at.desc()
        offset = (page - 1) * page_size

        count_result = await self._db.execute(
            select(func.count()).select_from(self.model)
        )
        total = count_result.scalar_one()

        result = await self._db.execute(
            select(self.model).order_by(order).offset(offset).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def create(self, **kwargs: Any) -> ModelT:
        instance = self.model(**kwargs)
        self._db.add(instance)
        await self._db.flush()
        await self._db.refresh(instance)
        return instance

    async def update(self, instance: ModelT, **kwargs: Any) -> ModelT:
        for key, value in kwargs.items():
            setattr(instance, key, value)
        await self._db.flush()
        await self._db.refresh(instance)
        return instance

    async def delete(self, instance: ModelT) -> None:
        await self._db.delete(instance)
        await self._db.flush()

    async def exists(self, **kwargs: Any) -> bool:
        conditions = [
            getattr(self.model, k) == v for k, v in kwargs.items()
        ]
        result = await self._db.execute(
            select(func.count()).select_from(self.model).where(*conditions)
        )
        return result.scalar_one() > 0

    async def get_or_create(self, defaults: dict[str, Any] | None = None, **kwargs: Any) -> tuple[ModelT, bool]:
        from sqlalchemy.exc import IntegrityError
        conditions = [getattr(self.model, k) == v for k, v in kwargs.items()]
        result = await self._db.execute(select(self.model).where(*conditions))
        instance = result.scalar_one_or_none()
        if instance:
            return instance, False
        create_kwargs = {**(defaults or {}), **kwargs}
        try:
            async with self._db.begin_nested():  # savepoint, preserves caller transaction
                instance = await self.create(**create_kwargs)
            return instance, True
        except IntegrityError:
            # Only treat the expected unique constraint as a collision; unrelated
            # integrity failures must propagate. Implement dialect-specific constraint
            # classification before using this generic helper in production.
            result = await self._db.execute(select(self.model).where(*conditions))
            existing = result.scalar_one_or_none()
            if existing is None:
                raise
            return existing, False
```

**Rules:**
- Always call `flush()` not `commit()` inside repository methods — the session lifecycle belongs to the request via `get_db()` dependency
- `get_or_404()` lives here — services call it and get a typed instance back
- `order_by` on every list query — without it, pagination is non-deterministic

---

## Part 2 — [PG] Pagination schema

Place in `app/shared/pagination.py`.

```python
import math
from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int

    @classmethod
    def create(cls, items: list[T], total: int, page: int, page_size: int) -> "Page[T]":
        pages = math.ceil(total / page_size) if page_size > 0 else 0
        return cls(items=items, total=total, page=page, page_size=page_size, pages=pages)
```

Usage in a service:

```python
from app.shared.pagination import Page
from app.features.posts.schema import PostResponse

async def list_posts(self, page: int, page_size: int) -> Page[PostResponse]:
    posts, total = await self._repo.list(page, page_size)
    return Page.create(
        items=[PostResponse.model_validate(p) for p in posts],
        total=total,
        page=page,
        page_size=page_size,
    )
```

Usage in a router:

```python
from app.shared.pagination import Page

@router.get("/", response_model=Page[PostResponse])
async def list_posts(
    service: ServiceDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return await service.list_posts(page, page_size)
```

---

## Part 3 — [PG] Filtering

Add to `app/shared/repository.py` or inline in feature repositories.

```python
from datetime import datetime
from sqlalchemy import and_

class FilteredRepository(BaseRepository[ModelT]):
    """Extend BaseRepository with dynamic filtering."""

    def _apply_filters(self, stmt, filters: dict[str, Any]):
        for field, value in filters.items():
            if value is None:
                continue
            col = getattr(self.model, field, None)
            if col is None:
                continue

            if isinstance(value, str):
                stmt = stmt.where(col.ilike(f"%{value}%"))
            elif isinstance(value, dict):
                if "gte" in value:
                    stmt = stmt.where(col >= value["gte"])
                if "lte" in value:
                    stmt = stmt.where(col <= value["lte"])
            else:
                stmt = stmt.where(col == value)
        return stmt

    async def search(
        self,
        filters: dict[str, Any],
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ModelT], int]:
        base = select(self.model)
        filtered = self._apply_filters(base, filters)

        count_result = await self._db.execute(
            select(func.count()).select_from(filtered.subquery())
        )
        total = count_result.scalar_one()

        result = await self._db.execute(
            filtered
            .order_by(self.model.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(result.scalars().all()), total
```

**Rules:**
- Use `ilike` for user-facing string search — case-insensitive
- Never pass raw user input into `text()` — always use column operators
- Filter at the database level — never load all rows and filter in Python

---

## Part 4 — [PG] Bulk operations

```python
from sqlalchemy import insert

class BulkRepository(BaseRepository[ModelT]):

    async def bulk_create(self, records: list[dict[str, Any]]) -> int:
        """Insert >100 records efficiently. Returns count inserted."""
        if not records:
            return 0
        await self._db.execute(insert(self.model), records)
        await self._db.flush()
        return len(records)

    async def bulk_update(
        self,
        where_clause,
        values: dict[str, Any],
    ) -> int:
        result = await self._db.execute(
            update(self.model)
            .where(where_clause)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        await self._db.flush()
        return result.rowcount

    async def bulk_delete(self, where_clause) -> int:
        result = await self._db.execute(
            delete(self.model)
            .where(where_clause)
            .execution_options(synchronize_session=False)
        )
        await self._db.flush()
        return result.rowcount
```

When to use bulk vs individual:
- **< 100 records**: individual `create()` / `update()` — simpler, ORM events fire correctly
- **>= 100 records**: bulk operations — 10–100x faster, but ORM events do NOT fire
- Bulk insert does not return instances — if you need them, query back after flush

---

## Part 5 — [SOFT] Soft delete

Add to the model that needs soft delete:

```python
# In the model
from datetime import datetime
from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

class Post(BaseModel):
    __tablename__ = "posts"
    # ... other columns ...

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None, index=True
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
```

Add to the repository:

```python
import uuid
from datetime import UTC, datetime

class SoftDeleteRepository(BaseRepository[ModelT]):

    async def get_by_id(self, record_id: uuid.UUID, include_deleted: bool = False) -> ModelT | None:
        stmt = select(self.model).where(self.model.id == record_id)
        if not include_deleted:
            stmt = stmt.where(self.model.deleted_at.is_(None))
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_404(self, record_id: uuid.UUID, include_deleted: bool = False) -> ModelT:
        from fastapi import HTTPException, status
        instance = await self.get_by_id(record_id, include_deleted=include_deleted)
        if instance is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{self.model.__name__} not found",
            )
        return instance

    async def list(self, page: int = 1, page_size: int = 20, include_deleted: bool = False):
        order = self.model.created_at.desc()
        offset = (page - 1) * page_size

        base = select(self.model)
        if not include_deleted:
            base = base.where(self.model.deleted_at.is_(None))

        count_result = await self._db.execute(
            select(func.count()).select_from(base.subquery())
        )
        total = count_result.scalar_one()

        result = await self._db.execute(
            base.order_by(order).offset(offset).limit(page_size)
        )
        return list(result.scalars().all()), total

    async def soft_delete(self, instance: ModelT) -> ModelT:
        instance.deleted_at = datetime.now(UTC)
        await self._db.flush()
        return instance

    async def restore(self, instance: ModelT) -> ModelT:
        instance.deleted_at = None
        await self._db.flush()
        return instance
```

**When to use soft vs hard delete:**
- **Soft delete**: audit trail required, records may need recovery, foreign keys exist elsewhere
- **Hard delete**: GDPR right-to-erasure, temporary data, no audit requirement

---

## Part 6 — [MONGO] Beanie CRUD patterns

```python
# app/features/posts/model.py
import uuid
from datetime import UTC, datetime
from beanie import Document, Indexed
from pydantic import Field


class Post(Document):
    title: str
    content: str
    author_id: uuid.UUID
    is_published: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "posts"
        indexes = ["author_id", "is_published"]
```

```python
# app/features/posts/repository.py
import uuid
from beanie import PydanticObjectId
from app.features.posts.model import Post


class PostRepository:

    async def get_by_id(self, post_id: PydanticObjectId) -> Post | None:
        return await Post.get(post_id)

    async def list(self, page: int = 1, page_size: int = 20) -> tuple[list[Post], int]:
        skip = (page - 1) * page_size
        total = await Post.find().count()
        posts = await Post.find().skip(skip).limit(page_size).to_list()
        return posts, total

    async def list_by_author(self, author_id: uuid.UUID) -> list[Post]:
        return await Post.find(Post.author_id == author_id).to_list()

    async def create(self, **kwargs) -> Post:
        post = Post(**kwargs)
        await post.insert()
        return post

    async def update(self, post: Post, **kwargs) -> Post:
        from datetime import UTC, datetime
        kwargs["updated_at"] = datetime.now(UTC)
        await post.set(kwargs)
        return post

    async def delete(self, post: Post) -> None:
        await post.delete()

    async def upsert(self, filter_expr, create_kwargs: dict, update_kwargs: dict) -> Post:
        # filter_expr must be a Beanie expression, e.g. Post.slug == slug
        # find_one() does NOT accept a plain dict — use column expressions
        existing = await Post.find_one(filter_expr)
        if existing:
            await existing.set(update_kwargs)
            return existing
        return await self.create(**create_kwargs)
```

Aggregation pipeline for complex queries:

```python
async def get_post_stats(self, author_id: uuid.UUID) -> dict:
    pipeline = [
        {"$match": {"author_id": str(author_id)}},
        {"$group": {
            "_id": "$is_published",
            "count": {"$sum": 1},
        }},
    ]
    results = await Post.aggregate(pipeline).to_list()
    return {str(r["_id"]): r["count"] for r in results}
```

---

## Part 7 — Relationship loading [PG]

**Rule: always load relationships explicitly — never rely on lazy loading in async code.**

Lazy loading raises `MissingGreenlet` in async SQLAlchemy. Use `selectinload` or `joinedload`:

```python
from sqlalchemy.orm import selectinload, joinedload

# selectinload — separate query, best for one-to-many
result = await self._db.execute(
    select(Post)
    .options(selectinload(Post.comments))
    .where(Post.id == post_id)
)

# joinedload — single JOIN query, best for many-to-one / one-to-one
result = await self._db.execute(
    select(Post)
    .options(joinedload(Post.author))
    .where(Post.id == post_id)
)
```

**When to use each:**
- `selectinload` → one-to-many (post → comments) — avoids cartesian product
- `joinedload` → many-to-one (post → author) — single row, more efficient
- `lazy="raise"` on relationship definition — raises if accessed without explicit load, catches N+1 at dev time

```python
# In model definition
from sqlalchemy.orm import relationship
comments: Mapped[list["Comment"]] = relationship(
    back_populates="post", lazy="raise"
)
```

---

## Checklist

- [ ] All repositories inherit `BaseRepository` — no raw `session.query()` calls
- [ ] `flush()` used in repository, never `commit()` — session managed by `get_db()`
- [ ] Every list query has `order_by` — pagination is deterministic
- [ ] Count and data queries are separate — no `.count()` on result sets
- [ ] `get_or_404()` used for all lookup-by-id operations in services
- [ ] `[PG]` Relationships use `selectinload`/`joinedload` — no lazy loading in async code
- [ ] `[PG]` Dynamic filters use column operators — no `text()` with user input
- [ ] `[SOFT]` `deleted_at` indexed — queries filtering soft-deleted rows are fast
- [ ] `[MONGO]` Documents registered in `init_beanie()` call in lifespan
- [ ] Bulk operations used for >100 records — not individual ORM creates in a loop

## Integrity and pagination gate

Prefer PostgreSQL INSERT ... ON CONFLICT on a specific unique constraint for get-or-create. The savepoint example assumes READ COMMITTED and must classify the expected constraint before treating an IntegrityError as a duplicate; at stricter isolation retry the whole unit of work when appropriate. Use tenant/ownership predicates on every CRUD path, including counts, exports and soft deletes. Validate filter/sort allowlists; use deterministic keyset ordering including a unique tie-breaker, signed or validated cursor bounds, and maximum page sizes. Test race conditions, rollback of prior changes, cross-tenant access and duplicate ordering keys.
