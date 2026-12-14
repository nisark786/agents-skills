# FastAPI — Models & Schemas

SQLAlchemy 2.0 mapped models and Pydantic v2 schemas. These are separate concerns — models are persistence, schemas are the API contract. Never return a model directly from a router.

---

## Rules — read before writing any model or schema

1. Every model inherits `BaseModel` from `app.shared.base_model` — never define `id`, `created_at`, or `updated_at` on individual models.
2. Use `Mapped[type]` and `mapped_column()` — never the legacy `Column()` syntax.
3. `__tablename__` is always plural snake_case: `users`, `blog_posts`, `post_tags`.
4. No business logic in models. Models are data containers — validation and logic belong in the service layer.
5. Response schemas never expose internal fields: `hashed_password`, `deleted_at`, internal FKs.
6. `model_config = {"from_attributes": True}` on every `*Response` schema.
7. Use `str | None` not `Optional[str]` — Python 3.13 union syntax throughout.

---

## Part 1 — SQLAlchemy 2.0 Model Patterns

### Basic model

```python
# app/features/users/model.py
import uuid
from sqlalchemy import String, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.shared.base_model import BaseModel


class User(BaseModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
```

### Column patterns

```python
from decimal import Decimal
from sqlalchemy import String, Text, Integer, Boolean, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
import uuid

# Required string with max length
title: Mapped[str] = mapped_column(String(255), nullable=False)

# Optional string
subtitle: Mapped[str | None] = mapped_column(String(255), nullable=True)

# Long text
content: Mapped[str] = mapped_column(Text, nullable=False)

# Integer with default
view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

# Decimal for money — never use Float for currency
price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

# JSONB for flexible metadata
metadata_: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

# Foreign key
author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)

# Nullable foreign key
parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
```

### Enums

```python
# app/features/posts/model.py
import enum
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column


class PostStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    archived = "archived"


class Post(BaseModel):
    __tablename__ = "posts"

    # ...
    status: Mapped[PostStatus] = mapped_column(
        SAEnum(PostStatus, name="post_status", create_constraint=True),
        default=PostStatus.draft,
        nullable=False,
    )
```

**Rule:** Inherit from both `str` and `enum.Enum` — this makes the enum JSON-serialisable by default and comparable to strings.

### One-to-many relationship

```python
# Parent side (User has many Posts)
from sqlalchemy.orm import Mapped, mapped_column, relationship

class User(BaseModel):
    __tablename__ = "users"
    # ...
    posts: Mapped[list["Post"]] = relationship("Post", back_populates="author", lazy="noload")


# Child side (Post belongs to User)
class Post(BaseModel):
    __tablename__ = "posts"

    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    author: Mapped["User"] = relationship("User", back_populates="posts", lazy="noload")
```

**Rule:** Always set `lazy="noload"` on relationships. Load them explicitly with `selectinload()` or `joinedload()` in queries. Never rely on lazy loading in async context — it raises `MissingGreenlet`.

### Many-to-many with association table

```python
# app/features/posts/model.py
import uuid
from sqlalchemy import Table, Column, ForeignKey
from sqlalchemy.orm import Mapped, relationship
from app.shared.base_model import Base  # DeclarativeBase, not BaseModel

# Association table — no class, no BaseModel, no timestamps
post_tags = Table(
    "post_tags",
    Base.metadata,
    Column("post_id", ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Post(BaseModel):
    __tablename__ = "posts"
    # ...
    tags: Mapped[list["Tag"]] = relationship(
        "Tag", secondary=post_tags, back_populates="posts", lazy="noload"
    )


class Tag(BaseModel):
    __tablename__ = "tags"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    posts: Mapped[list["Post"]] = relationship(
        "Post", secondary=post_tags, back_populates="tags", lazy="noload"
    )
```

### [TENANT] Multi-tenancy column

```python
import uuid
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.shared.base_model import BaseModel


class Post(BaseModel):
    __tablename__ = "posts"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # ... other columns
```

Add `tenant_id` to every model that belongs to a tenant. The repository layer always filters by `tenant_id` — never trust a client-supplied tenant ID.

---

## Part 2 — Pydantic v2 Schema Patterns

### Schema naming convention

```
{Model}Create   — fields required to create (POST body)
{Model}Update   — all fields optional (PATCH body)
{Model}Response — what the API returns (never includes internal fields)
{Model}List     — paginated response wrapper
{Model}Filter   — query parameters for listing/filtering
```

### Basic schemas

```python
# app/features/users/schema.py
import uuid
from datetime import datetime
from pydantic import BaseModel, EmailStr, field_validator, model_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    password_confirm: str
    full_name: str

    @model_validator(mode="after")
    def passwords_match(self) -> "UserCreate":
        if self.password != self.password_confirm:
            raise ValueError("Passwords do not match")
        return self

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class UserUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
    # Note: hashed_password is NOT here — intentional


class UserList(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int
```

### model_dump — which variant to use

```python
# exclude_none=True — omit keys whose value is None
# Use for PATCH: only update fields the caller explicitly provided as non-null
data = user_update.model_dump(exclude_none=True)
# {"full_name": "Alice"} — email was None, excluded

# exclude_unset=True — omit keys the caller never sent at all
# Use for PATCH when you need to distinguish None (clear the field) from not-sent (leave unchanged)
data = user_update.model_dump(exclude_unset=True)
# {} if caller sent {}; {"email": None} if caller sent {"email": null}

# Default (include everything)
# Use for CREATE where all fields are required
data = user_create.model_dump()
```

**Rule:** Use `exclude_unset=True` for PATCH operations in repositories. Use `exclude_none=True` when None has no semantic meaning in the domain.

### Validators (Pydantic v2 syntax)

```python
from pydantic import BaseModel, field_validator, model_validator
from typing import Self


class ProductCreate(BaseModel):
    name: str
    price: float
    discount_price: float | None = None

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name cannot be empty")
        return v

    @field_validator("price")
    @classmethod
    def price_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Price must be positive")
        return v

    @model_validator(mode="after")
    def discount_less_than_price(self) -> Self:
        if self.discount_price is not None and self.discount_price >= self.price:
            raise ValueError("Discount price must be less than regular price")
        return self
```

### Enums in schemas

```python
from app.features.posts.model import PostStatus  # reuse the same enum

class PostCreate(BaseModel):
    title: str
    content: str
    status: PostStatus = PostStatus.draft  # default to draft


class PostResponse(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    status: PostStatus  # serialises as "draft" / "published" / "archived"
    author_id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
```

### Nested response schemas

```python
class TagResponse(BaseModel):
    id: uuid.UUID
    name: str
    model_config = {"from_attributes": True}


class PostResponse(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    status: PostStatus
    author: UserResponse        # nested — only when you explicitly load the relationship
    tags: list[TagResponse]     # nested list
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
```

**Rule:** Only nest a related schema when you have explicitly loaded that relationship with `selectinload()` in the query. If the relationship is `noload` and you try to serialise it, you'll get an `MissingGreenlet` error.

---

## Part 3 — Complete Worked Example

Blog post feature: enum status, FK to user, many-to-many tags.

### Model

```python
# app/features/posts/model.py
import enum
import uuid
from sqlalchemy import String, Text, Enum as SAEnum, ForeignKey, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.shared.base_model import Base, BaseModel


class PostStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    archived = "archived"


post_tags = Table(
    "post_tags",
    Base.metadata,
    Column("post_id", ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Post(BaseModel):
    __tablename__ = "posts"

    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[PostStatus] = mapped_column(
        SAEnum(PostStatus, name="post_status"), default=PostStatus.draft, nullable=False
    )
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)

    author: Mapped["User"] = relationship("User", lazy="noload")
    tags: Mapped[list["Tag"]] = relationship("Tag", secondary=post_tags, back_populates="posts", lazy="noload")


class Tag(BaseModel):
    __tablename__ = "tags"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)

    posts: Mapped[list["Post"]] = relationship("Post", secondary=post_tags, back_populates="tags", lazy="noload")
```

### Schemas

```python
# app/features/posts/schema.py
import uuid
from datetime import datetime
from pydantic import BaseModel, field_validator
from app.features.posts.model import PostStatus


class TagResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    model_config = {"from_attributes": True}


class PostCreate(BaseModel):
    title: str
    content: str
    status: PostStatus = PostStatus.draft
    tag_ids: list[uuid.UUID] = []

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Title cannot be empty")
        return v


class PostUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    status: PostStatus | None = None
    tag_ids: list[uuid.UUID] | None = None


class PostResponse(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    status: PostStatus
    author_id: uuid.UUID
    tags: list[TagResponse]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PostList(BaseModel):
    items: list[PostResponse]
    total: int
    page: int
    page_size: int


class PostFilter(BaseModel):
    status: PostStatus | None = None
    author_id: uuid.UUID | None = None
    tag_slug: str | None = None
```

---

## Part 4 — Anti-Patterns

```python
# WRONG — legacy Column() syntax, don't use in SQLAlchemy 2.0
class Post(Base):
    id = Column(UUID, primary_key=True)
    title = Column(String(255))

# RIGHT
class Post(BaseModel):
    __tablename__ = "posts"
    title: Mapped[str] = mapped_column(String(255), nullable=False)


# WRONG — returning SQLAlchemy model directly from router
@router.get("/{post_id}")
async def get_post(post_id: uuid.UUID, db: DbSession):
    post = await db.get(Post, post_id)
    return post  # exposes hashed_password, internal fields, causes serialisation errors

# RIGHT — always go through a Pydantic schema
@router.get("/{post_id}", response_model=PostResponse)
async def get_post(post_id: uuid.UUID, service: ServiceDep):
    return await service.get_post(post_id)


# STYLE PREFERENCE — Pydantic v2 deep-copies list defaults, so `= []` is safe
# but Field(default_factory=list) is more explicit and mirrors dataclass convention
class PostCreate(BaseModel):
    tag_ids: list[uuid.UUID] = []

# PREFERRED — explicit, no ambiguity
from pydantic import Field
class PostCreate(BaseModel):
    tag_ids: list[uuid.UUID] = Field(default_factory=list)


# WRONG — Optional[str] in Python 3.13
from typing import Optional
class UserUpdate(BaseModel):
    email: Optional[str] = None

# RIGHT
class UserUpdate(BaseModel):
    email: str | None = None


# WRONG — accessing lazy relationship in async context
user = await db.get(User, user_id)
print(user.posts)  # raises MissingGreenlet

# RIGHT — load explicitly
from sqlalchemy.orm import selectinload
result = await db.execute(select(User).options(selectinload(User.posts)).where(User.id == user_id))
user = result.scalar_one_or_none()
```

---

## Checklist

- [ ] All models inherit `BaseModel` from `app.shared.base_model`
- [ ] No `Column()` — only `mapped_column()` with `Mapped[type]` annotations
- [ ] `__tablename__` is plural snake_case
- [ ] All relationships have `lazy="noload"`
- [ ] All enums inherit from both `str` and `enum.Enum`
- [ ] All new models imported in `migrations/env.py`
- [ ] Response schemas have `model_config = {"from_attributes": True}`
- [ ] Response schemas exclude `hashed_password` and other internal fields
- [ ] PATCH schemas use `str | None = None` for every field
- [ ] `model_dump(exclude_unset=True)` used in repository update calls
- [ ] No `Optional[str]` — using `str | None` throughout
- [ ] `uv run ruff check app/` and `uv run mypy app/` pass
