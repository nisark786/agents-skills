# FastAPI — Authentication

Prescriptive auth patterns for FastAPI. Run the Intake, then follow only the tagged sections that apply.

---

## Intake — ask before starting

**Q1 — Auth type?**
> "What authentication does this service need?"

- JWT self-hosted → use `[JWT]` tags
- JWT + Google/GitHub OAuth → use `[JWT]` + `[OAUTH]` tags
- API key (service-to-service) → use `[APIKEY]` tags
- No auth → skip this skill entirely

**Q2 — Refresh token storage?** `[JWT]` only
> "Where do you store refresh tokens for revocation?"

- Redis (recommended) → use `[REDIS]` tags
- Database → use `[DB_REFRESH]` tags

**Q3 — RBAC?**
> "Do users have different roles (admin, moderator, user)?"

- Yes → use `[RBAC]` tags
- No → skip `[RBAC]` tags

---

## Part 1 — User model setup [JWT] [RBAC]

### [RBAC] Add role to User model

```python
# app/features/users/model.py
import enum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Boolean, Enum as SAEnum
from app.shared.base_model import BaseModel


class UserRole(str, enum.Enum):
    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"


class User(BaseModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # [RBAC]
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole), default=UserRole.USER, nullable=False
    )

    # [OAUTH] for OAuth users who have no password
    oauth_provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    oauth_sub: Mapped[str | None] = mapped_column(String(255), nullable=True)
```

---

## Part 2 — Security utilities [JWT]

```python
# app/core/security.py
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(
    subject: str | Any,
    token_type: str,
    expires_delta: timedelta,
    jti: str | None = None,
) -> str:
    expire = datetime.now(UTC) + expires_delta
    payload = {
        "sub": str(subject),
        "exp": expire,
        "type": token_type,
        "jti": jti or str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_access_token(subject: str | Any) -> str:
    return create_token(
        subject,
        "access",
        timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(subject: str | Any) -> tuple[str, str]:
    """Returns (token, jti) — store jti for revocation."""
    jti = str(uuid.uuid4())
    token = create_token(
        subject,
        "refresh",
        timedelta(days=settings.refresh_token_expire_days),
        jti=jti,
    )
    return token, jti


def decode_token(token: str, expected_type: str = "access") -> dict:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        if payload.get("type") != expected_type:
            raise CREDENTIALS_EXCEPTION
        if payload.get("sub") is None:
            raise CREDENTIALS_EXCEPTION
        return payload
    except JWTError:
        raise CREDENTIALS_EXCEPTION
```

---

## Part 3 — Auth schemas [JWT]

```python
# app/features/auth/schema.py
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
```

---

## Part 4 — Refresh token storage

### [REDIS] Redis-backed refresh tokens

```python
# app/features/auth/token_store.py
from app.core.database import get_redis
from app.core.config import settings


async def store_refresh_token(user_id: str, jti: str) -> None:
    redis = await get_redis()
    key = f"refresh:{user_id}:{jti}"
    ttl = settings.refresh_token_expire_days * 86400
    await redis.setex(key, ttl, "valid")


async def is_refresh_token_valid(user_id: str, jti: str) -> bool:
    redis = await get_redis()
    return bool(await redis.exists(f"refresh:{user_id}:{jti}"))


async def revoke_refresh_token(user_id: str, jti: str) -> None:
    redis = await get_redis()
    await redis.delete(f"refresh:{user_id}:{jti}")


async def revoke_all_refresh_tokens(user_id: str) -> None:
    """Logs user out of all devices."""
    redis = await get_redis()
    keys = await redis.keys(f"refresh:{user_id}:*")
    if keys:
        await redis.delete(*keys)
```

### [DB_REFRESH] Database-backed refresh tokens

```python
# app/features/auth/model.py (add to existing models)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, ForeignKey, DateTime
from app.shared.base_model import BaseModel
import uuid


class RefreshToken(BaseModel):
    __tablename__ = "refresh_tokens"

    jti: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
```

---

## Part 5 — Auth service [JWT]

```python
# app/features/auth/service.py
import uuid
from fastapi import HTTPException, status
from app.core.security import (
    verify_password, hash_password,
    create_access_token, create_refresh_token, decode_token,
)
from app.features.users.repository import UserRepository
from app.features.users.schema import UserResponse
from app.features.auth.schema import LoginRequest, TokenResponse, RegisterRequest

# [REDIS]
from app.features.auth.token_store import (
    store_refresh_token, is_refresh_token_valid, revoke_refresh_token,
)


class AuthService:
    def __init__(self, user_repo: UserRepository) -> None:
        self._user_repo = user_repo

    async def register(self, data: RegisterRequest) -> UserResponse:
        existing = await self._user_repo.get_by_email(data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )
        user = await self._user_repo.create(
            email=data.email,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
        )
        return UserResponse.model_validate(user)

    async def login(self, data: LoginRequest) -> TokenResponse:
        user = await self._user_repo.get_by_email(data.email)
        if not user or not verify_password(data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is disabled",
            )
        access_token = create_access_token(str(user.id))
        refresh_token, jti = create_refresh_token(str(user.id))

        # [REDIS]
        await store_refresh_token(str(user.id), jti)

        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    async def refresh(self, refresh_token: str) -> TokenResponse:
        payload = decode_token(refresh_token, expected_type="refresh")
        user_id = payload["sub"]
        jti = payload["jti"]

        # [REDIS] Revocation check
        if not await is_refresh_token_valid(user_id, jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token revoked or expired",
            )

        # Rotate: issue new FIRST, store, THEN revoke old
        # (if store fails, user can retry with original token — not permanently locked out)
        new_access = create_access_token(user_id)
        new_refresh, new_jti = create_refresh_token(user_id)

        # [REDIS] 1. Store new token before revoking old
        await store_refresh_token(user_id, new_jti)

        # [REDIS] 2. Only revoke old after new is safely stored
        await revoke_refresh_token(user_id, jti)

        return TokenResponse(access_token=new_access, refresh_token=new_refresh)

    async def logout(self, refresh_token: str) -> None:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
            # [REDIS]
            await revoke_refresh_token(payload["sub"], payload["jti"])
        except HTTPException:
            pass  # already invalid — treat as logged out

    # NOTE — access token denylist [REDIS]:
    # Short-lived access tokens (≤30 min) are acceptable without a denylist for most apps.
    # If you need instant access token invalidation on logout, store revoked JTIs in Redis:
    #   await redis.setex(f"denied_access:{payload['jti']}", access_token_ttl, "1")
    # Then in decode_token or get_current_user, check:
    #   if await redis.exists(f"denied_access:{jti}"): raise CREDENTIALS_EXCEPTION
```

---

## Part 6 — Auth router [JWT]

```python
# app/features/auth/router.py
from typing import Annotated
from fastapi import APIRouter, Depends, status
from app.shared.dependencies import DbSession, CurrentUser
from app.features.users.repository import UserRepository
from app.features.auth.service import AuthService
from app.features.auth.schema import LoginRequest, RegisterRequest, TokenResponse, RefreshRequest
from app.features.users.schema import UserResponse

router = APIRouter(tags=["auth"])


def get_auth_service(db: DbSession) -> AuthService:
    return AuthService(UserRepository(db))


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register new user",
)
async def register(data: RegisterRequest, service: AuthServiceDep):
    return await service.register(data)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Login — get access + refresh tokens",
)
async def login(data: LoginRequest, service: AuthServiceDep):
    return await service.login(data)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh(data: RefreshRequest, service: AuthServiceDep):
    return await service.refresh(data.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Logout — revoke refresh token",
)
async def logout(data: RefreshRequest, service: AuthServiceDep) -> None:
    await service.logout(data.refresh_token)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user",
)
async def me(current_user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(current_user)
```

---

## Part 7 — OAuth2 with Google [OAUTH]

```python
# app/core/config.py — add:
# google_client_id: str
# google_client_secret: str
# google_redirect_uri: str = "http://localhost:8000/auth/google/callback"

# app/main.py — add BEFORE including the oauth_router:
# from starlette.middleware.sessions import SessionMiddleware
# app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)
# authlib uses request.session (server-side session) to store the OAuth state parameter

# app/features/auth/oauth.py
import secrets
from authlib.integrations.starlette_client import OAuth, OAuthError
from starlette.requests import Request
from starlette.responses import RedirectResponse
from fastapi import APIRouter, HTTPException, status
from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.features.users.repository import UserRepository
from app.features.auth.service import AuthService
from app.features.auth.token_store import store_refresh_token  # [REDIS]
from app.shared.dependencies import DbSession

oauth = OAuth()
oauth.register(
    name="google",
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

oauth_router = APIRouter(prefix="/auth", tags=["auth"])


@oauth_router.get("/google", summary="Redirect to Google login")
async def google_login(request: Request):
    redirect_uri = settings.google_redirect_uri
    # state parameter prevents CSRF — authlib generates it automatically
    return await oauth.google.authorize_redirect(request, redirect_uri)


@oauth_router.get("/google/callback", summary="Google OAuth callback")
async def google_callback(request: Request, db: DbSession):
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    userinfo = token.get("userinfo")
    if not userinfo:
        raise HTTPException(status_code=400, detail="No user info returned from Google")

    repo = UserRepository(db)
    user = await repo.get_by_email(userinfo["email"])

    if not user:
        # First OAuth login — create account
        user = await repo.create(
            email=userinfo["email"],
            full_name=userinfo.get("name", ""),
            hashed_password=hash_password(secrets.token_hex(32)),  # unguessable placeholder; no login path exists
            is_verified=True,
            oauth_provider="google",
            oauth_sub=userinfo["sub"],
        )
    else:
        # Update oauth fields if missing
        if not user.oauth_sub:
            await repo.update(user, oauth_provider="google", oauth_sub=userinfo["sub"])

    access_token = create_access_token(str(user.id))
    refresh_token, jti = create_refresh_token(str(user.id))
    await store_refresh_token(str(user.id), jti)

    # Redirect to frontend with tokens (or return JSON for SPAs)
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}
```

---

## Part 8 — RBAC [RBAC]

RBAC is handled entirely via dependencies — never in route handlers or service methods for access control decisions.

```python
# app/shared/dependencies.py (additions — from dependency-injection.md)
from app.features.users.model import UserRole

def require_role(*roles: UserRole):
    async def _dep(user: Annotated[User, Depends(get_current_active_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {[r.value for r in roles]}",
            )
        return user
    return _dep


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
ModeratorOrAdmin = Annotated[User, Depends(require_role(UserRole.MODERATOR, UserRole.ADMIN))]
```

**Can pattern** — object-level permission checks in service layer:

```python
# app/features/posts/permissions.py
from app.features.users.model import User, UserRole
from app.features.posts.model import Post


def can_edit_post(user: User, post: Post) -> bool:
    return user.id == post.author_id or user.role == UserRole.ADMIN


def can_delete_post(user: User, post: Post) -> bool:
    return user.id == post.author_id or user.role in (UserRole.ADMIN, UserRole.MODERATOR)
```

Usage in service:

```python
from app.features.posts.permissions import can_edit_post

class PostService:
    async def update_post(self, post_id, data, actor: User) -> PostResponse:
        post = await self._repo.get_by_id(post_id)
        if not post:
            raise HTTPException(404, "Post not found")
        if not can_edit_post(actor, post):
            raise HTTPException(403, "Cannot edit this post")
        updated = await self._repo.update(post, **data.model_dump(exclude_none=True))
        return PostResponse.model_validate(updated)
```

---

## Part 9 — API key auth [APIKEY]

```python
# app/core/security.py (additions)
import secrets
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader
from app.core.config import settings

api_key_header_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


def generate_api_key() -> tuple[str, str]:
    """Returns (raw_key, hashed_key). Store only the hash. Send raw to client once."""
    raw = secrets.token_urlsafe(32)
    hashed = pwd_context.hash(raw)
    return raw, hashed


async def verify_api_key(
    api_key: Annotated[str | None, Security(api_key_header_scheme)],
    db: DbSession,
) -> "ApiKey":
    if not api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key required")
    # Load all active keys and verify (use cache for performance)
    from app.features.apikeys.repository import ApiKeyRepository
    repo = ApiKeyRepository(db)
    db_key = await repo.find_by_prefix(api_key[:8])  # index by first 8 chars
    if not db_key or not verify_password(api_key, db_key.hashed_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    return db_key
```

---

## Security rules — non-negotiable

| Rule | Detail |
|------|--------|
| Access token TTL | 30 minutes maximum |
| Refresh token rotation | Rotate on every use — old token invalidated immediately |
| Refresh token revocation | Redis or DB — never trust a token that isn't in the store |
| Password hashing | bcrypt, cost factor ≥ 12 (passlib default) |
| Never log | Tokens, passwords, hashed passwords |
| Rate limit `/auth/token` | Use slowapi or nginx: max 5 req/min per IP |
| HTTPS only in production | HSTS header, reject HTTP |
| `is_active` check | Always check before issuing tokens — not just at login |

---

## Anti-patterns

```python
# WRONG — JWT without expiry
payload = {"sub": user_id}  # no "exp" — token valid forever

# WRONG — symmetric secret shared across microservices
# If one service is compromised, all tokens are compromised
# Use RS256 asymmetric keys for multi-service architectures

# WRONG — trusting JWT claims without verifying signature
import base64, json
header, payload, sig = token.split(".")
data = json.loads(base64.b64decode(payload + "=="))  # NEVER do this

# WRONG — storing tokens in localStorage from the backend perspective
# Document clearly: tell the frontend to use memory + HttpOnly refresh cookie

# WRONG — checking roles in the router
@router.delete("/{id}")
async def delete_user(user_id: uuid.UUID, user: CurrentUser):
    if user.role != "admin":  # belongs in a dependency or permissions module
        raise HTTPException(403)
    ...
```

---

## Checklist

- [ ] `[JWT]` Access tokens expire in ≤ 30 minutes
- [ ] `[JWT]` Refresh tokens have a unique `jti` field
- [ ] `[REDIS]` Refresh tokens stored in Redis with matching TTL
- [ ] `[REDIS]` Old refresh token deleted on rotation
- [ ] `[REDIS]` Logout revokes token in Redis immediately
- [ ] Passwords hashed with bcrypt (never stored plain)
- [ ] `is_active` checked on every login
- [ ] `hashed_password` never appears in any response schema
- [ ] `/auth/token` rate-limited
- [ ] `[RBAC]` Role checks via `require_role()` dep — never inline in routes
- [ ] `[RBAC]` Object-level checks via `can_*()` functions in service layer
- [ ] `[OAUTH]` State parameter used (authlib handles automatically)
- [ ] `[APIKEY]` Keys stored hashed — raw key shown only once at creation
