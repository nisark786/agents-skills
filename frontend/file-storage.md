# File Storage

Cloud file uploads for Next.js 16 App Router. Prescriptive patterns for Vercel Blob, S3, and R2.

## Stack decision

| Provider | Use when |
|---|---|
| **Vercel Blob** | Deployed on Vercel (simplest setup) |
| **Cloudflare R2** | Self-hosted/Docker (S3-compatible, no egress fees) |
| **AWS S3** | Already in AWS ecosystem |

**Rule:** Use presigned URLs for all uploads over 4MB — never proxy large files through Next.js.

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

## Part 1 — Small file upload via Server Action

```ts
// features/avatars/actions/uploadAvatar.ts
'use server'
import { put } from '@vercel/blob'
import { revalidateTag } from 'next/cache'
import { requireServerSession } from '@/lib/auth'
import { ok, fail } from '@/lib/action-result'
import type { ActionResult } from '@/lib/action-result'

const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_SIZE = 4 * 1024 * 1024 // 4MB

export async function uploadAvatar(
  _prev: ActionResult,
  formData: FormData
): Promise<ActionResult<{ url: string }>> {
  const session = await requireServerSession()
  const file = formData.get('avatar')

  if (!(file instanceof File)) return fail('No file provided')
  if (!ALLOWED_TYPES.includes(file.type)) return fail('Must be JPEG, PNG or WebP')
  if (file.size > MAX_SIZE) return fail('File must be under 4MB')

  let blob: Awaited<ReturnType<typeof put>>
  try {
    blob = await put(`avatars/${session.user.id}/${file.name}`, file, {
      access: 'public',
      contentType: file.type,
    })
  } catch {
    return fail('Upload failed. Please try again.')
  }

  await db.user.update({
    where: { id: session.user.id },
    data: { avatarUrl: blob.url },
  })

  revalidateTag(`user-${session.user.id}`, 'max')
  return ok({ url: blob.url })
}
```

---

## Part 2 — Large file upload with presigned URL + progress

### Route handler — generate presigned URL server-side

```ts
// app/api/upload/presign/route.ts
import { createPresignedPost } from '@aws-sdk/s3-presigned-post'
import { S3Client } from '@aws-sdk/client-s3'
import { requireServerSession } from '@/lib/auth'
import { z } from 'zod'

const s3 = new S3Client({ region: process.env.AWS_REGION })

const schema = z.object({
  filename: z.string().min(1),
  contentType: z.string().regex(/^(image|video|application)\//),
  size: z.number().max(100 * 1024 * 1024), // 100MB max
})

export async function POST(request: Request) {
  const session = await requireServerSession()
  const body = schema.safeParse(await request.json())
  if (!body.success) return Response.json({ error: 'Invalid request' }, { status: 400 })

  const { filename, contentType, size } = body.data
  const key = `uploads/${session.user.id}/${Date.now()}-${filename}`

  const { url, fields } = await createPresignedPost(s3, {
    Bucket: process.env.AWS_S3_BUCKET!,
    Key: key,
    Conditions: [
      ['content-length-range', 0, size],
      ['eq', '$Content-Type', contentType],
    ],
    Fields: { 'Content-Type': contentType },
    Expires: 300, // 5 minutes
  })

  return Response.json({ url, fields, key })
}
```

### Upload hook with progress tracking

```ts
// features/files/hooks/useFileUpload.ts
import { useState, useCallback } from 'react'

type UploadState = {
  progress: number
  status: 'idle' | 'uploading' | 'done' | 'error'
  url: string | null
  error: string | null
}

export function useFileUpload() {
  const [state, setState] = useState<UploadState>({
    progress: 0, status: 'idle', url: null, error: null,
  })

  const upload = useCallback(async (file: File): Promise<string | null> => {
    setState({ progress: 0, status: 'uploading', url: null, error: null })

    // 1. Get presigned URL
    const res = await fetch('/api/upload/presign', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: file.name, contentType: file.type, size: file.size }),
    })
    if (!res.ok) {
      setState(s => ({ ...s, status: 'error', error: 'Failed to get upload URL' }))
      return null
    }
    const { url, fields, key } = await res.json()

    // 2. Upload direct to S3 with progress
    return new Promise((resolve, reject) => {
      const formData = new FormData()
      Object.entries(fields).forEach(([k, v]) => formData.append(k, v as string))
      formData.append('file', file)

      const xhr = new XMLHttpRequest()
      xhr.upload.addEventListener('progress', e => {
        if (e.lengthComputable) {
          setState(s => ({ ...s, progress: Math.round((e.loaded / e.total) * 100) }))
        }
      })
      xhr.addEventListener('load', () => {
        if (xhr.status === 204) {
          const fileUrl = `https://${process.env.NEXT_PUBLIC_S3_BUCKET}.s3.${process.env.NEXT_PUBLIC_AWS_REGION}.amazonaws.com/${key}`
          setState({ progress: 100, status: 'done', url: fileUrl, error: null })
          resolve(fileUrl)
        } else {
          setState(s => ({ ...s, status: 'error', error: 'Upload failed' }))
          reject(new Error('Upload failed'))
        }
      })
      xhr.addEventListener('error', () => {
        setState(s => ({ ...s, status: 'error', error: 'Network error' }))
        reject(new Error('Network error'))
      })
      xhr.open('POST', url)
      xhr.send(formData)
    })
  }, [])

  return { ...state, upload }
}
```

---

## Part 3 — Upload UI component

```tsx
// features/files/components/FileUpload.tsx
'use client'
import { useCallback } from 'react'
import { useFileUpload } from '../hooks/useFileUpload'

type FileUploadProps = {
  accept: string
  maxSizeMb: number
  onUpload: (url: string) => void
  label: string
}

export function FileUpload({ accept, maxSizeMb, onUpload, label }: FileUploadProps) {
  const { progress, status, error, upload } = useFileUpload()
  const [sizeError, setSizeError] = useState<string | null>(null)
  const displayError = sizeError ?? error

  const handleChange = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    setSizeError(null)
    const file = e.target.files?.[0]
    if (!file) return
    if (file.size > maxSizeMb * 1024 * 1024) {
      setSizeError(`File must be under ${maxSizeMb}MB`)
      return
    }
    const url = await upload(file)
    if (url) onUpload(url)
  }, [upload, maxSizeMb, onUpload])

  return (
    <div>
      <label htmlFor="file-upload">{label}</label>
      <input
        id="file-upload"
        type="file"
        accept={accept}
        onChange={handleChange}
        disabled={status === 'uploading'}
        aria-describedby={displayError ? 'file-error' : undefined}
      />
      {status === 'uploading' && (
        <div
          role="progressbar"
          aria-valuenow={progress}
          aria-valuemin={0}
          aria-valuemax={100}
          className="mt-2"
        >
          <div style={{ width: `${progress}%` }} className="h-2 bg-primary transition-all rounded" />
          <span className="sr-only">Uploading: {progress}%</span>
        </div>
      )}
      {displayError && (
        <p id="file-error" role="alert" className="text-destructive text-sm mt-1">
          {displayError}
        </p>
      )}
      {status === 'done' && (
        <p className="text-sm text-green-600 mt-1">Upload complete</p>
      )}
    </div>
  )
}
```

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

Always delete from storage when removing from DB — never leave orphaned files.

```ts
// features/avatars/actions/deleteAvatar.ts
'use server'
import { del } from '@vercel/blob'
import { revalidateTag } from 'next/cache'
import { requireServerSession } from '@/lib/auth'
import { ok, fail } from '@/lib/action-result'
import type { ActionResult } from '@/lib/action-result'

export async function deleteAvatar(): Promise<ActionResult> {
  const session = await requireServerSession()
  const user = await db.user.findUnique({ where: { id: session.user.id } })
  if (!user?.avatarUrl) return fail('No avatar to delete')

  await del(user.avatarUrl) // delete from storage first
  await db.user.update({
    where: { id: session.user.id },
    data: { avatarUrl: null },
  })
  revalidateTag(`user-${session.user.id}`, 'max')
  return ok(undefined)
}
```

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
- Public bucket with predictable key names — always use `userId/timestamp-filename` paths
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


## Mandatory upload contract (supersedes illustrative public-URL examples)

Use the backend upload-intent contract, not client-generated storage keys or public URLs. Presign only an opaque server-issued key in private quarantine; enforce size and content constraints supported by the provider. After upload, call authenticated finalize with the intent ID and wait for verified status; a storage 2xx is not availability. Use an authorized application download URL or short-lived signed GET. Never trust browser MIME metadata or return raw private bucket URLs. R2 and S3 signing capabilities differ: verify against the target provider. Delete by authorized ID, commit a tombstone and schedule durable storage cleanup. Cover cancellation, retries, scan failures, replay and cross-tenant access.
