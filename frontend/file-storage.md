# File Storage

Cloud file uploads for Next.js 16 App Router. Prescriptive patterns for Vercel Blob, S3, and R2.

## Stack decision

| Provider | Use when |
|---|---|
| **Vercel Blob** | Deployed on Vercel (simplest setup) |
| **Cloudflare R2** | Self-hosted/Docker (S3-compatible, no egress fees) |
| **AWS S3** | Already in AWS ecosystem |

**Default:** Use direct-to-storage uploads when body limits, memory or throughput justify them. Verify actual deployment limits; 4MB is not universal.

---

## Upload strategy decision tree

```
File size?
├── < 4MB → Direct Server Action upload (simple)
└── > 4MB → Presigned URL upload (bypass Next.js, upload direct to storage)

Need progress tracking?
├── Yes → Presigned URL with XMLHttpRequest
└── No → Either approach works
```

---

## Part 1 — Small uploads

Choose direct application uploads only within measured ingress, framework and hosting body limits (including multipart overhead). Authenticate and authorize before accepting bytes; enforce actual streamed size, validate content, scan and quarantine. Do not make an object public before verification. Use the same intent and availability lifecycle as large uploads.

## Part 2 — Private direct upload contract

The API owns upload intent creation, object keys, provider signing, verification and download authorization. See [backend upload contract](../backend/file-uploads.md). The browser never constructs a storage URL or treats transport success as file availability.

Contract (adapt to the actual API and validate response schemas):
- POST /api/uploads/intents: authenticated, CSRF-protected; accepts filename metadata, declared size and type. Returns opaque intent ID and provider upload instructions with expiry. Restrict the upload destination to the configured provider.
- Upload bytes with the prescribed method and exact signed headers/fields, without forwarding application credentials.
- POST /api/uploads/intents/{id}/finalize: authenticated, CSRF-protected, idempotent. Returns pending, rejected or verified status. No client-provided object key or URL.
- GET /api/uploads/intents/{id}: authorized status lookup. Return an opaque file ID only when verified and available.
- GET /api/files/{id}: authorized download or short-lived signed redirect.

Implement cancellation, timeouts, bounded polling and runtime response validation. If finalization is pending, show verification in progress. If rejected, show a safe error. If network status is unknown, reconcile the intent rather than creating duplicate uploads. Use XMLHttpRequest for upload progress only where needed; never expose credentials to the object store.

## Part 3 — Upload UI

The UI state machine is idle → uploading → verifying → available / rejected / cancelled. Report upload-byte progress separately from verification. Use a labelled file input, unique IDs, keyboard accessible cancellation and a status live region. Client MIME and size checks are convenience only. Invoke the success callback with a verified file ID, not a URL. Cancel active requests on unmount or account change and ignore stale completions. Test unmount, retry, failed scan, oversized upload, expired intent and unauthorized status lookup.

---

## Part 4 — Client-side image crop before upload

```tsx
// features/avatars/components/AvatarCrop.tsx
'use client'
import ReactCrop, { type Crop } from 'react-image-crop'
import 'react-image-crop/dist/ReactCrop.css'
import { useState, useRef } from 'react'

export function AvatarCrop({ src, onCrop }: { src: string; onCrop: (blob: Blob) => void }) {
  const [crop, setCrop] = useState<Crop>({ unit: '%', width: 100, height: 100, x: 0, y: 0 })
  const imgRef = useRef<HTMLImageElement>(null)

  async function handleComplete() {
    if (!imgRef.current) return
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')!
    const { naturalWidth, naturalHeight } = imgRef.current
    canvas.width = 200
    canvas.height = 200
    ctx.drawImage(
      imgRef.current,
      (crop.x / 100) * naturalWidth,
      (crop.y / 100) * naturalHeight,
      (crop.width / 100) * naturalWidth,
      (crop.height / 100) * naturalHeight,
      0, 0, 200, 200
    )
    canvas.toBlob(blob => { if (blob) onCrop(blob) }, 'image/webp', 0.9)
  }

  return (
    <div>
      <ReactCrop crop={crop} onChange={setCrop} aspect={1} circularCrop>
        <img ref={imgRef} src={src} alt="Crop preview" />
      </ReactCrop>
      <button type="button" onClick={handleComplete}>Apply crop</button>
    </div>
  )
}
```

---

## Part 5 — File type validation (client + server)

Always validate on BOTH sides:
- **Client:** `file.type` and `file.size` for fast UX feedback
- **Server:** magic bytes, not just MIME type (MIME can be spoofed)

```ts
// src/lib/validateFileMagicBytes.ts
const MAGIC_BYTES: Record<string, number[]> = {
  'image/jpeg': [0xFF, 0xD8, 0xFF],
  'image/png':  [0x89, 0x50, 0x4E, 0x47],
  'application/pdf': [0x25, 0x50, 0x44, 0x46],
}

// WebP requires two checks: RIFF at bytes 0-3 AND "WEBP" at bytes 8-11
// (AVI files also start with RIFF, so checking only RIFF is insufficient)
const WEBP_RIFF = [0x52, 0x49, 0x46, 0x46]
const WEBP_MARKER = [0x57, 0x45, 0x42, 0x50]

export async function validateFileMagicBytes(
  file: File,
  expectedType: string
): Promise<boolean> {
  if (expectedType === 'image/webp') {
    const buffer = await file.slice(0, 12).arrayBuffer()
    const bytes = new Uint8Array(buffer)
    return (
      WEBP_RIFF.every((b, i) => bytes[i] === b) &&
      WEBP_MARKER.every((b, i) => bytes[8 + i] === b)
    )
  }
  const expected = MAGIC_BYTES[expectedType]
  if (!expected) return false
  const buffer = await file.slice(0, expected.length).arrayBuffer()
  const bytes = new Uint8Array(buffer)
  return expected.every((byte, i) => bytes[i] === byte)
}

// In Server Action:
const isValidType = await validateFileMagicBytes(file, file.type)
if (!isValidType) return fail('Invalid file type')
```

---

## Part 6 — Deleting files

Authorize by file ID and tenant. In a single database transaction mark the file unavailable and insert a durable cleanup event. A worker deletes the server-owned storage object idempotently, retries transient failures and reconciles orphans. Never delete storage first and then hope the database update succeeds; never accept a caller-provided deletion URL. Invalidate affected cache entries after commit.

---

## Part 7 — Cloudflare R2 (self-hosted alternative)

R2 is S3-compatible. Replace the S3 client with:

```ts
// src/lib/r2.ts
import { S3Client } from '@aws-sdk/client-s3'

export const r2 = new S3Client({
  region: 'auto',
  endpoint: `https://${process.env.CF_ACCOUNT_ID}.r2.cloudflarestorage.com`,
  credentials: {
    accessKeyId: process.env.R2_ACCESS_KEY_ID!,
    secretAccessKey: process.env.R2_SECRET_ACCESS_KEY!,
  },
})
```

All `createPresignedPost`, `PutObjectCommand`, `DeleteObjectCommand` calls work identically against R2.

---

## Anti-patterns

- Proxying large files through Next.js — use presigned URLs for >4MB
- Trusting `file.type` on the server — validate magic bytes
- Storing file URLs only in React state — always persist to DB immediately after upload
- Not deleting from storage on DB delete — always clean up orphaned files
- Public bucket with predictable key names — always use `server-generated opaque key` paths
- No `content-length-range` condition on presigned URL — attackers can upload arbitrarily large files

---

## Checklist

- [ ] File type validated client-side (MIME) AND server-side (magic bytes)
- [ ] File size validated on both client and server
- [ ] Files >4MB use presigned URL flow, not Server Action
- [ ] Progress bar shown with `role="progressbar"` and `aria-valuenow`
- [ ] `aria-describedby` wires error message to input
- [ ] Delete action removes from storage before nulling DB field
- [ ] Storage keys use user-scoped paths, not predictable names
- [ ] Presigned URL has `content-length-range` condition


## Mandatory upload contract

Use the backend upload-intent contract, not client-generated storage keys or public URLs. Presign only an opaque server-issued key in private quarantine; enforce size and content constraints supported by the provider. After upload, call authenticated finalize with the intent ID and wait for verified status; a storage 2xx is not availability. Use an authorized application download URL or short-lived signed GET. Never trust browser MIME metadata or return raw private bucket URLs. R2 and S3 signing capabilities differ: verify against the target provider. Delete by authorized ID, commit a tombstone and schedule durable storage cleanup. Cover cancellation, retries, scan failures, replay and cross-tenant access.
