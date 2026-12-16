# FastAPI — File Uploads

Prescriptive patterns for handling file uploads securely. Run the **Intake** first.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Storage backend**
> "Where will uploaded files be stored?"

- AWS S3 → use `[S3]` tags
- Cloudflare R2 → use `[R2]` tags (R2 is S3-compatible, same code with different endpoint)
- Local disk (dev/testing only) → use `[LOCAL]` tags
- Vercel Blob → use `[BLOB]` tags

**Q2 — File size**
> "What is the maximum file size you need to support?"

- Under 4 MB → direct multipart upload through FastAPI
- 4 MB or larger → presigned URL flow (client uploads directly to storage)
- Both → implement presigned URL flow; it handles both sizes

**Q3 — Image processing**
> "Do uploaded images need resizing or thumbnail generation?"

- Yes → use `[IMG]` tags
- No → skip `[IMG]` sections

---

## Part 1 — Dependencies

```bash
# Core
uv add python-multipart          # required for UploadFile

# [S3] [R2]
uv add aiobotocore aiofiles

# [LOCAL]
uv add aiofiles

# [BLOB]
uv add vercel-blob               # or use httpx directly with the Vercel Blob API

# [IMG]
uv add pillow
```

Add to `core/config.py`:

```python
# [S3]
aws_access_key_id: str
aws_secret_access_key: str
aws_region: str = "us-east-1"
s3_bucket: str

# [R2]
r2_account_id: str
r2_access_key_id: str
r2_secret_access_key: str
r2_bucket: str
r2_endpoint: str  # https://<account_id>.r2.cloudflarestorage.com

# [LOCAL]
upload_dir: str = "uploads"

# [BLOB]
vercel_blob_token: str
```

---

## Part 2 — Magic byte validation (always required)

Place in `app/shared/file_validation.py`. Never trust `Content-Type` from the client.

```python
from fastapi import HTTPException, UploadFile, status

MAGIC_BYTES: dict[str, bytes] = {
    "image/jpeg": bytes([0xFF, 0xD8, 0xFF]),
    "image/png": bytes([0x89, 0x50, 0x4E, 0x47]),
    "image/gif": bytes([0x47, 0x49, 0x46]),
    "application/pdf": bytes([0x25, 0x50, 0x44, 0x46]),
}

WEBP_RIFF = bytes([0x52, 0x49, 0x46, 0x46])
WEBP_MARKER = bytes([0x57, 0x45, 0x42, 0x50])


async def validate_magic_bytes(
    file: UploadFile, allowed_types: list[str], max_size: int = 10 * 1024 * 1024
) -> tuple[bytes, str]:
    """
    Read up to max_size bytes, validate magic bytes, reset position.
    Returns (content, detected_mime_type). Never trust file.content_type from client.
    Raises 413 if file exceeds max_size, 422 if type is not allowed.
    """
    content = await file.read(max_size + 1)
    await file.seek(0)

    if len(content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {max_size // (1024 * 1024)} MB limit",
        )

    header = content[:12]
    detected = _detect_type(header)

    if detected not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"File type not allowed. Allowed: {allowed_types}",
        )
    return content, detected


def _detect_type(header: bytes) -> str | None:
    # WebP: check RIFF header AND WEBP marker
    if header[:4] == WEBP_RIFF and header[8:12] == WEBP_MARKER:
        return "image/webp"

    for mime, magic in MAGIC_BYTES.items():
        if header[: len(magic)] == magic:
            return mime

    return None


def sanitise_filename(filename: str) -> str:
    """Strip path traversal, replace spaces, keep extension only."""
    import re
    # Keep only the basename — strip any path components
    basename = filename.split("/")[-1].split("\\")[-1]
    # Replace spaces and special chars with underscores
    safe = re.sub(r"[^\w.\-]", "_", basename)
    # Prevent dotfiles or names starting with dot
    return safe.lstrip(".") or "upload"
```

---

## Part 3 — Direct multipart upload (< 4 MB)

```python
# app/features/files/router.py
import uuid
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from app.shared.dependencies import CurrentUser
from app.shared.file_validation import validate_magic_bytes, sanitise_filename
from app.features.files.service import FileService

router = APIRouter()

ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp", "image/gif"]
MAX_SIZE_BYTES = 4 * 1024 * 1024  # 4 MB


@router.post("/upload/image", status_code=201)
async def upload_image(
    current_user: CurrentUser,
    service: Annotated[FileService, Depends(get_file_service)],
    file: UploadFile = File(...),
):
    # 1. Read and validate magic bytes — size-capped, type detected from bytes not client header
    content, detected_type = await validate_magic_bytes(file, ALLOWED_IMAGE_TYPES, max_size=MAX_SIZE_BYTES)

    # 2. Sanitise filename
    safe_name = sanitise_filename(file.filename or "upload")

    # 3. Generate storage key — never use original filename as key
    key = f"{current_user.id}/{uuid.uuid4()}/{safe_name}"

    # 4. Upload with detected MIME type — never trust file.content_type from client
    url = await service.upload(content=content, key=key, content_type=detected_type)

    return {"url": url, "key": key}
```

---

## Part 4 — Private direct-to-object-storage uploads

Use an upload-intent state machine: pending → uploaded → verified → available (or rejected/expired).

1. Authenticate and authorize the uploader. Check tenant quota, allowed content types and maximum declared size. Persist an expiring intent with random server-generated key, owner, tenant, expected size and status.
2. Sign only that key in a private quarantine bucket/prefix using short-lived credentials. Prefer presigned POST with content-length-range and exact conditions where supported; PUT signatures do not automatically enforce a maximum size. Verify provider capabilities, including R2 differences.
3. Browser uploads directly and reports only the opaque intent ID. Never accept a caller-provided public URL, storage location or ownership assertion.
4. Finalize idempotently: lock the intent, verify tenant/owner/status/expiry, HEAD the exact object, enforce actual size, inspect bytes (not MIME metadata), scan malware, reject unsafe archives, and validate checksum where applicable.
5. Bind verification to an immutable object version or copy to a separate protected key; avoid time-of-check/time-of-use replacement using an unexpired upload URL. Expose the file only after verification succeeds.
6. Persist the server-derived object reference, not a user URL. Serve through an authorized download endpoint or short-lived signed GET. Use safe Content-Disposition, no-sniff and an isolated origin for untrusted content.
7. Reconcile expired intents and orphaned objects with a durable job; implement idempotent cleanup and audit events. Never delete an object before committing a database transition that makes it unavailable.

Test cross-tenant confirmation, arbitrary URLs, oversized objects, replay, overwrite after verification, scan failure, expired intent and storage outage. Do not claim upload completion from an HTTP 2xx response from storage alone.

---

## Part 5 — [LOCAL] Local disk storage (dev/testing only)

```python
import aiofiles
from pathlib import Path
from app.core.config import settings


async def save_to_disk(content: bytes, key: str) -> str:
    path = Path(settings.upload_dir) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiofiles.open(path, "wb") as f:
        await f.write(content)
    return f"/static/{key}"
```

Mount static files in `main.py`:
```python
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory=settings.upload_dir), name="static")
```

**Never use local disk in production** — files are lost on container restart and can't be shared across instances.

---

## Part 6 — [IMG] Image processing

Pillow is synchronous (CPU-bound). Always run it in a thread executor — never block the event loop.

```python
import asyncio
from io import BytesIO
from PIL import Image


async def create_thumbnail(content: bytes, max_size: tuple[int, int] = (300, 300)) -> bytes:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _resize_sync, content, max_size)


def _resize_sync(content: bytes, max_size: tuple[int, int]) -> bytes:
    with Image.open(BytesIO(content)) as img:
        img.thumbnail(max_size, Image.LANCZOS)
        output = BytesIO()
        # Preserve format; default to WEBP for smaller size
        fmt = img.format or "WEBP"
        img.save(output, format=fmt, quality=85, optimize=True)
        return output.getvalue()
```

Upload both original and thumbnail:

```python
async def upload_image_with_thumbnail(content: bytes, key: str, content_type: str):
    thumb_content = await create_thumbnail(content)
    thumb_key = key.replace("/", "/thumb_", 1)  # e.g. user/uuid/thumb_file.jpg

    await asyncio.gather(
        storage.upload(content=content, key=key, content_type=content_type),
        storage.upload(content=thumb_content, key=thumb_key, content_type="image/webp"),
    )
    return key, thumb_key
```

---

## Part 7 — Delete pattern

**Always soft-delete the DB record first, then delete from storage.**

```python
async def delete_file(self, file_id: uuid.UUID, user_id: uuid.UUID) -> None:
    file = await self._repo.get_or_404(file_id)

    if file.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not your file")

    # 1. Soft-delete DB record first — if storage deletion fails, the record is still gone from the app
    await self._repo.soft_delete(file)

    # 2. Delete from storage — if this fails, log it and schedule a retry; don't fail the request
    try:
        await storage.delete(key=file.storage_key)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).error(
            "Storage deletion failed for key %s: %s", file.storage_key, exc
        )
        # Queue for async retry via background task / ARQ job
```

---

## Part 8 — Security rules (non-negotiable)

1. **Never trust `Content-Type`** — validate magic bytes for every upload
2. **Never use the original filename as the storage key** — always generate a UUID key
3. **Presigned URLs expire in 15 minutes** — never issue non-expiring upload URLs
4. **Keys are user-scoped**: `{user_id}/{uuid}/{safe_name}` — verify ownership on confirm
5. **[S3]** Set bucket CORS policy to your domain only
6. **[S3]** Block public access on the bucket — serve via CloudFront or presigned GET URLs for private files

---

## Checklist

- [ ] Magic byte validation on every direct upload — `content_type` from client ignored
- [ ] File size checked after reading content — 413 for oversized files
- [ ] Storage key uses UUID — never original filename
- [ ] `[S3]` `region_name` always specified in boto3 client — not defaulting to us-east-1
- [ ] `[S3]` Presigned URL expires in 900s (15 min)
- [ ] `[S3]` Confirm endpoint verifies key prefix matches `current_user.id`
- [ ] `[IMG]` Pillow runs in `run_in_executor` — event loop not blocked
- [ ] Delete: DB record soft-deleted before storage deletion attempted
- [ ] Delete: storage failure is logged and queued — request still succeeds
- [ ] `[LOCAL]` Local storage never used outside dev/testing
