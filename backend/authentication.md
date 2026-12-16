# FastAPI — Authentication

Prescriptive auth patterns for FastAPI. Run the Intake, then follow only the tagged sections that apply.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Auth type?**
> "What authentication does this service need?"

- JWT self-hosted → use `[JWT]` tags
- JWT + Google/GitHub OAuth → use `[JWT]` + `[OAUTH]` tags
- API key (service-to-service) → use `[APIKEY]` tags
- No auth → skip this skill entirely

**Q2 — Refresh token storage?** `[JWT]` only
> "Where do you store refresh tokens for revocation?"

- Redis only with atomic family rotation, durable revocation and documented failure semantics → use `[REDIS]` tags
- Transactional database (recommended when identity state is in PostgreSQL) → use `[DB_REFRESH]` tags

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
from sqlalchemy import String, Boolean, UniqueConstraint, Enum as SAEnum
from app.shared.base_model import BaseModel


class UserRole(str, enum.Enum):
    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"


class User(BaseModel):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("oauth_provider", "oauth_sub"),)  # use issuer as provider identity

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)  # external-only accounts may lack password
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

Install compatible releases of PyJWT[crypto] and pwdlib[argon2]. Use the same contract in setup and dependency-injection. Do not use the OAuth resource owner password credentials grant (RFC 9700); a first-party JSON login endpoint is separate.

```python
# app/core/security.py — first-party HS256 example, not an OIDC verifier
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from fastapi import HTTPException, status
from app.core.config import settings

pwd_context = PasswordHash.recommended()  # Argon2id for new passwords
DUMMY_HASH = pwd_context.hash("dummy-password-for-timing")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(subject: str, session_id: str) -> str:
    now = datetime.now(UTC)
    return jwt.encode({
        "sub": str(UUID(subject)), "sid": str(UUID(session_id)),
        "iss": settings.jwt_issuer, "aud": settings.jwt_audience,
        "iat": now, "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "jti": str(uuid4()), "type": "access",
    }, settings.secret_key, algorithm="HS256")

def decode_token(token: str) -> dict:
    try:
        claims = jwt.decode(
            token, settings.secret_key, algorithms=["HS256"],
            issuer=settings.jwt_issuer, audience=settings.jwt_audience,
            options={"require": ["sub", "sid", "iss", "aud", "iat", "exp", "jti", "type"]},
        )
        if claims["type"] != "access":
            raise ValueError("wrong token type")
        UUID(claims["sub"])
        UUID(claims["sid"])
        UUID(claims["jti"])
        return claims
    except (InvalidTokenError, ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid credentials",
                            headers={"WWW-Authenticate": "Bearer"}) from None
```

Configure a unique high-entropy signing key, explicit issuer and audience, a short access lifetime, HTTPS, and key rotation. For multiple independently trusted services, prefer asymmetric signing with allowlisted algorithms and validated keys. For OIDC use a maintained verifier, never this first-party decoder. A JWT is not a session database; check active user and session revocation/authorization version as required by the threat model. Offload memory-hard hashing from async event loops with a bounded thread pool; benchmark concurrency, rate limit and support legacy hash verification plus rehash on login. Never copy claims from an unverified token.

---

## Part 3 — Auth schemas and transport [JWT]

Distinguish browser sessions from non-browser token clients. Browser login returns a minimal user DTO and sets a Secure, HttpOnly, host-only cookie; refresh and logout use cookie-only credentials, strict Origin/CSRF protection and Cache-Control: no-store. Prefer a same-origin BFF for cross-service tokens. Do not return refresh credentials to browser JavaScript. For a trusted non-browser client, define a separate token response schema and secure storage contract. Never represent a first-party JSON login endpoint as an OAuth password grant.

## Part 4 — Durable session and refresh-token storage [DB_REFRESH / REDIS]

Prefer opaque refresh credentials from secrets.token_urlsafe(32) and store only a cryptographic digest. A database-backed implementation needs:

- sessions: UUID primary key, user FK, created_at, absolute/idle expiry, revoked_at, authorization version and optional device metadata.
- refresh_tokens: unique digest, session FK, parent ID (unique when non-null), issued_at, expires_at, consumed_at. Retain spent token history for the replay detection window.
- sessions and refresh_tokens are indexed for bounded queries. Expiry cleanup must not erase replay history prematurely.
- A single transaction owns session lock, active-user check, token consumption and replacement insertion; the session row is the serialization point for rotation and revocation. Acquire locks in the same order everywhere. Do not perform network I/O while holding these locks.

Rotation algorithm (pseudocode; implement against project repository and migration, not a drop-in function):

1. Look up digest without exposing it in logs; reject unknown or expired credentials generically.
2. Lock its session row (SELECT ... FOR UPDATE). Re-read token and session under the lock. Check user active, authorization version, absolute/idle expiry and revocation.
3. If the credential was consumed, mark the entire session family revoked, persist a security event and commit before returning unauthorized. Do not raise inside a transaction that would roll back the revocation.
4. Otherwise create a new random secret, insert its digest with unique parent reference, mark old token consumed, and commit. Return new credentials only after durable success.
5. A failed commit returns failure, not a token. A lost response followed by replay may require reauthentication; do not silently weaken replay detection.

Redis alternative: require an atomic script or transaction over same-slot keys, family-level replay history, atomic revocation, persistence/failover analysis and fail-closed behavior. Separate EXISTS/SET/DELETE is prohibited. Never use KEYS for logout-all; use an authoritative user/session index or auth version with atomic revocation. Validate behavior under eviction, failover, Redis outage and concurrent use.

## Part 5 — Auth service [JWT]

- Register: normalize according to the account policy, enforce uniqueness in the database and handle the specific unique-constraint conflict. Verify identity before enabling restricted access. Do not reveal account existence where enumeration would be harmful.
- Login: use the actual password hash or DUMMY_HASH for nonexistent users; do password verification in a bounded worker thread. Apply account and IP/device-aware rate limits; return a generic credential failure. Check user status and policy, enforce MFA where required, rotate session and commit before issuing credentials.
- Refresh: execute the rotation algorithm above; re-check the active user and session. Never perform read-then-store-then-delete as separate operations.
- Logout: revoke the session atomically; for logout-all, revoke every session or increment the authoritative auth version. Define immediate vs bounded access-token invalidation explicitly. Clear browser cookies only according to the transport contract; never claim server revocation succeeded when the store is unavailable.
- Password change/reset, privilege changes and disabling users must apply the documented session-revocation policy. Use single-use expiring reset credentials, audit without secrets and test concurrent operations.

## Part 6 — Auth router [JWT]

Expose a first-party JSON login, session lookup, refresh and logout contract; registration is optional (invite-only/admin-created applications must not expose signup). Apply exact content types, body size bounds, generic error DTOs and authentication-specific rate limits. Commit writes before sending success. Use HTTPBearer for an application bearer scheme, or OAuth2AuthorizationCodeBearer for real delegated OAuth. Use 401 with WWW-Authenticate for invalid bearer credentials, 403 for authenticated-but-forbidden operations. Cookie-based mutations additionally require CSRF protection. Access-sensitive operations must validate both resource and tenant ownership. See [dependency injection](dependency-injection.md).

## Part 7 — OIDC login with Google or another provider [OAUTH]

Use a maintained OIDC integration implementing Authorization Code + PKCE (S256), one-time state, nonce, exact registered redirect URIs and token verification (issuer, audience, signature, expiry and nonce). Use Secure/HttpOnly/SameSite cookies for temporary state, never store provider credentials in a signed-but-readable cookie. Configure the provider's actual library version; test callback and state failure.

Identify an external account by immutable (issuer, subject) with a database uniqueness constraint. Email is not an identity key: require a verified email when needed for contact, never automatically link or sign into an existing account using only a matching email. If an email collision exists, require authentication/reauthentication into the existing account followed by an explicit linking flow. Check active status even for external login. Use a nullable password hash or separate credential table for external-only users. Store provider tokens only if required, encrypted and narrowly scoped; never return them from callbacks. Complete the application's own session issuance in a committed transaction and redirect to an allowlisted relative URL. Generic callback errors only.

Tests: state/nonce replay, invalid signature/issuer/audience, unverified email, matching-email different subject, disabled user, simultaneous linking, open redirects, cookie leakage, provider outage and callback replay.

References: [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect), [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

---

## Part 8 — RBAC [RBAC]

Use dependencies for coarse-grained checks and enforce tenant, object, relationship and operation authorization in the service/data access layer. Default deny.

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

**Tenant and object permissions**

The role helper above can guard an explicitly global resource only. For a tenant resource derive permissions from its current membership, even when the user has an elevated role elsewhere. Resolve the authenticated subject first. Bind both the resource lookup and the conditional mutation to the verified tenant. Here `require_post_grant` checks active membership for the operation in the same transaction and protects it against concurrent revocation. Only a verified edit-any permission may remove the author predicate.

```python
from sqlalchemy import update

async def edit_post(db, actor, selected_tenant, post_id, change):
    grant = await require_post_grant(db, actor, selected_tenant, "posts:edit")
    stmt = update(Post).where(Post.tenant_id == grant.tenant_id,
                              Post.id == post_id,
                              Post.version == change.expected_version)
    if not grant.edit_any:
        stmt = stmt.where(Post.author_id == actor.id)
    stmt = stmt.values(title=change.title, version=Post.version + 1).returning(Post.id)
    result = await db.scalar(stmt)
    if result is None:
        raise NotFoundError("post_not_found", "Post unavailable")
    return result
```

For deletion require a distinct grant. Check affected rows before any downstream effect. Test foreign tenant, changed ownership, stale version and revoked role.

## Part 9 — API key identity

Issue a random public key identifier and a separate high-entropy secret. Enforce uniqueness on the public identifier, store a verifier and show the secret only once. Use HTTPS and a dedicated header. Rate-limit attempts and redact the header. Never accept the raw key as a principal.

1. Parse the documented bounded format. Reject absent or malformed credentials and unknown identifiers uniformly.
2. Verify the secret with the configured verifier using bounded work. Require an active, unexpired and unrevoked key, active service identity and a matching intended audience. Deny if identity storage is unavailable.
3. Return only the verified identity and scope. For each operation require current tenant membership, resource permission and key scope. Serialize sensitive writes with concurrent revocation where required.
4. Test rotation overlap and retirement, foreign tenant, expired key, wrong audience, denied operation and unavailable store.

## Security rules — non-negotiable

| Rule | Detail |
|------|--------|
| Access token TTL | 30 minutes maximum |
| Refresh token rotation | Atomic one-time consumption, replacement and family-level replay detection |
| Refresh token revocation | Durable authoritative session state; fail closed if unavailable |
| Password hashing | Argon2id for new credentials; verified legacy hashes may be upgraded after successful authentication |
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
- [ ] `[JWT]` Opaque refresh credentials have unique digests and parent constraints
- [ ] `[REDIS]` If Redis selected, family state and replay history survive the documented failure modes
- [ ] Consumed token history retained; concurrent replay revokes family atomically
- [ ] Logout revokes authoritative session; access-token invalidation SLA tested
- [ ] Passwords hashed with Argon2id for new credentials; legacy hash migration tested
- [ ] `is_active` and session status checked on login, refresh and protected operations
- [ ] `hashed_password` never appears in any response schema
- [ ] Login and refresh rate-limited with account and network signals
- [ ] `[RBAC]` Role checks via `require_role()` dep — never inline in routes
- [ ] `[RBAC]` Object-level checks via `can_*()` functions in service layer
- [ ] `[OAUTH]` OIDC state, nonce, PKCE, issuer/subject linking and callback security verified
- [ ] `[APIKEY]` Keys stored hashed — raw key shown only once at creation

## Release gate

Do not ship these illustrative JWT helpers without implementing authoritative sessions, authorization, MFA/recovery policy, secure transport and concurrency tests. For high-entropy API keys, consider a public key ID plus HMAC digest with a rotated server-held key; use constant-time comparison, scope and revocation. No automatic dependency migration without a locked integration test.
