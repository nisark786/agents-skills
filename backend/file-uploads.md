# FastAPI — File Uploads

Prescriptive patterns for handling file uploads securely. Run the **Intake** first.

---

## Intake — ask the user before starting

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

## Part 4 — [S3] [R2] Presigned URL flow (>= 4 MB)

The client uploads directly to S3/R2 — your server never handles the bytes.

### Step 1 — Server generates a presigned PUT URL

```python
# app/features/files/service.py
import uuid
import aiobotocore.session
from app.core.config import settings
from app.shared.file_validation import sanitise_filename


async def generate_upload_url(
    user_id: uuid.UUID,
    filename: str,
    content_type: str,
) -> dict[str, str]:
    safe_name = sanitise_filename(filename)
    key = f"{user_id}/{uuid.uuid4()}/{safe_name}"

    # [S3]
    endpoint_url = None
    access_key = settings.aws_access_key_id
    secret_key = settings.aws_secret_access_key
    region = settings.aws_region
    bucket = settings.s3_bucket

    # [R2] — override endpoint and credentials
    # endpoint_url = settings.r2_endpoint
    # access_key = settings.r2_access_key_id
    # secret_key = settings.r2_secret_access_key
    # region = "auto"
    # bucket = settings.r2_bucket

    session = aiobotocore.session.get_session()
    async with session.create_client(
        "s3",
        region_name=region,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        endpoint_url=endpoint_url,  # None for S3, URL for R2
    ) as client:
        presigned_url = await client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": bucket,
                "Key": key,
                "ContentType": content_type,
            },
            ExpiresIn=900,  # 15 minutes — maximum for uploads
        )

    # Build the final public URL (after upload completes)
    # [S3] Always include region — omitting it defaults to us-east-1 and breaks other regions
    public_url = f"https://{bucket}.s3.{region}.amazonaws.com/{key}"
    # [R2] public_url = f"https://{settings.r2_public_domain}/{key}"

    return {"upload_url": presigned_url, "key": key, "public_url": public_url}
```

### Step 2 — Router endpoint to request the presigned URL

```python
from pydantic import BaseModel

class PresignedUrlRequest(BaseModel):
    filename: str
    content_type: str
    size_bytes: int


@router.post("/upload/presigned")
async def request_presigned_url(
    current_user: CurrentUser,
    body: PresignedUrlRequest,
):
    ALLOWED = ["image/jpeg", "image/png", "image/webp", "video/mp4", "application/pdf"]
    if body.content_type not in ALLOWED:
        raise HTTPException(status_code=422, detail="Content type not allowed")

    result = await generate_upload_url(
        user_id=current_user.id,
        filename=body.filename,
        content_type=body.content_type,
    )
    return result
```

### Step 3 — Client performs the upload

```ts
// Frontend: PUT directly to S3 — never POST to your API
const { upload_url, public_url } = await api.post('/files/upload/presigned', {
  filename: file.name,
  content_type: file.type,
  size_bytes: file.size,
})

await fetch(upload_url, {
  method: 'PUT',
  body: file,
  headers: { 'Content-Type': file.type },
})

// Then save public_url to your database via your API
await api.post('/files/confirm', { url: public_url, key })
```

### Step 4 — Server confirms upload

```python
class ConfirmUploadRequest(BaseModel):
    key: str
    url: str

@router.post("/upload/confirm")
async def confirm_upload(
    current_user: CurrentUser,
    body: ConfirmUploadRequest,
    service: ServiceDep,
):
    # Verify the key belongs to this user
    if not body.key.startswith(f"{current_user.id}/"):
        raise HTTPException(status_code=403, detail="Key does not belong to user")

    # Optionally: verify the object actually exists in S3
    # await verify_object_exists(body.key)

    file_record = await service.save_file_record(
        user_id=current_user.id,
        key=body.key,
        url=body.url,
    )
    return file_record
```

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
