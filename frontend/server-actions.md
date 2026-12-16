# Server Actions

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

Next.js 16 · React 19.3 · TypeScript strict · Zod v4

---

## A typed result for expected failures

Use one project convention for expected validation and domain errors. Redirects and unexpected exceptions use framework control flow. Keep sensitive details server-side.

```ts
// src/lib/action-result.ts
export type ActionResult<T = void> =
  | { ok: true; data: T }
  | { ok: false; message: string; fieldErrors?: Record<string, string[]> }

export function ok<T>(data: T): ActionResult<T> {
  return { ok: true, data }
}

export function fail(
  message: string,
  fieldErrors?: Record<string, string[]>
): ActionResult<never> {
  return { ok: false, message, fieldErrors }
}
```

This is a UI result, separate from the FastAPI wire envelope. Validate responses and map only known error codes and allowed field names in the typed client.

---

## Part 1 — Basic mutation action

The application supplies `requireServerSession` and `apiFor`. Each adapter uses trusted upstreams, request-scoped credentials and bounded timeouts. Its mutation returns a discriminated result with either `{ok: true, data}` or `{ok: false, reason: 'rejected' | 'unknown'}`. Reconcile unknown outcomes before retry. Unexpected faults propagate to a safe boundary. Never catch cache refresh errors as a failed write. Use a stable operation key across retries when duplicates have consequences.

```ts
// features/products/actions/createProduct.ts
'use server'
import { revalidateTag } from 'next/cache'
import { z } from 'zod'
import { ok, fail, type ActionResult } from '@/lib/action-result'
import { requireServerSession } from '@/lib/auth'
import { apiFor } from '@/lib/server-api'

const schema = z.object({
  name: z.string().trim().min(1, { error: 'Name is required' }),
  price: z.coerce.number().positive({ error: 'Price must be positive' }),
})

export async function createProduct(
  _prev: ActionResult<{ id: string }> | null,
  formData: FormData
): Promise<ActionResult<{ id: string }>> {
  // 1. Auth — always first, before anything else
  const session = await requireServerSession()

  // 2. Validate
  const parsed = schema.safeParse({ name: formData.get('name'), price: formData.get('price') })
  if (!parsed.success) {
    return fail('Invalid input', z.flattenError(parsed.error).fieldErrors)
  }

  const result = await apiFor(session).createProduct(parsed.data)
  if (!result.ok) {
    return fail(result.reason === 'unknown'
      ? 'Check the product list before retrying.'
      : 'Product creation was declined.')
  }
  // Public catalog consumers tolerate stale data. The form uses the returned ID.
  revalidateTag('products', 'max')
  return ok({ id: result.data.id })
}

```

---

## Part 2 — useActionState (React 19)

Use `useActionState` for actions that receive previous state and form data. Narrow the result before accessing field errors.

```tsx
// features/products/components/CreateProductForm.tsx
'use client'
import { useActionState } from 'react'
import { createProduct } from '../actions/createProduct'
import { SubmitButton } from '@/components/ui/SubmitButton'

export function CreateProductForm() {
  const [state, action] = useActionState(createProduct, null)
  const errors = state && !state.ok ? state.fieldErrors : undefined
  return (
    <form action={action}>
      <label htmlFor="name">Name</label>
      <input id="name" name="name" required aria-invalid={!!errors?.name}
        aria-describedby={errors?.name ? 'name-error' : undefined} />
      {errors?.name && <p id="name-error">{errors.name[0]}</p>}
      <label htmlFor="price">Price</label>
      <input id="price" name="price" type="number" min="0.01" step="0.01" required
        aria-invalid={!!errors?.price} aria-describedby={errors?.price ? 'price-error' : undefined} />
      {errors?.price && <p id="price-error">{errors.price[0]}</p>}
      {state && !state.ok && <p role="alert">{state.message}</p>}
      {state?.ok && <p role="status">Created product {state.data.id}</p>}
      <SubmitButton label="Create product" />
    </form>
  )
}
```

## Part 3 — useFormStatus for submit button state

`useFormStatus` must be in a **child** component of the form — it cannot be in the same component that renders the `<form>`.

```tsx
// components/ui/SubmitButton.tsx
'use client'
import { useFormStatus } from 'react-dom'

export function SubmitButton({ label }: { label: string }) {
  const { pending } = useFormStatus()
  return (
    <button
      type="submit"
      disabled={pending}
      aria-disabled={pending}
      className="..."
    >
      {pending ? 'Saving...' : label}
    </button>
  )
}
```

---

## Part 4 — useOptimistic for instant UI

Call optimistic setters inside a React Action or transition, not directly in an ordinary event handler. Prefer form Actions or useActionState for mutations with expected errors.

```tsx
'use client'
import { useOptimistic, useState, useTransition } from 'react'

type Todo = { id: string; done: boolean; name: string }

export function TodoList({ todos, toggleTodo }: {
  todos: Todo[]
  toggleTodo: (id: string, done: boolean) => Promise<{ ok: boolean }>
}) {
  const [optimisticTodos, setOptimistic] = useOptimistic(
    todos, (state, change: { id: string; done: boolean }) =>
      state.map(t => t.id === change.id ? { ...t, done: change.done } : t),
  )
  const [pending, startTransition] = useTransition()
  const [error, setError] = useState<string | null>(null)

  function handleToggle(todo: Todo) {
    setError(null)
    startTransition(async () => {
      setOptimistic({ id: todo.id, done: !todo.done })
      try {
        const result = await toggleTodo(todo.id, !todo.done)
        if (!result.ok) setError('Update failed')
      } catch {
        setError('Update failed')
      }
    })
  }

  return <div>
    {error && <p role="alert">{error}</p>}
    <ul>{optimisticTodos.map(todo => <li key={todo.id}>
      <button disabled={pending} onClick={() => handleToggle(todo)}>
        {todo.done ? '✓' : '○'} {todo.name}
      </button>
    </li>)}</ul>
  </div>
}
```

The parent must supply authoritative updated todos after successful mutation (e.g. Server Action with appropriate cache invalidation); otherwise optimistic state returns to the old base. The action must be authorized and idempotent where necessary. Test success, failure, rapid interaction and authoritative refresh. Verify React version supports async Actions.

---

## Part 5 — File uploads via Server Action

```ts
// features/users/actions/uploadAvatar.ts
'use server'
import { ok, fail, type ActionResult } from '@/lib/action-result'
import { requireServerSession } from '@/lib/auth'
import { apiFor } from '@/lib/server-api'

const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_SIZE = 5 * 1024 * 1024 // 5MB

export async function uploadAvatar(
  _prev: ActionResult<{ url: string }> | null,
  formData: FormData
): Promise<ActionResult<{ url: string }>> {
  const session = await requireServerSession()
  const file = formData.get('avatar')

  if (!(file instanceof File)) return fail('No file provided')
  if (file.size > MAX_SIZE) return fail('File must be under 5MB')
  if (!ALLOWED_TYPES.includes(file.type)) return fail('Must be JPEG, PNG or WebP')

  // The backend verifies actual bytes, size, ownership and storage policy.
  const result = await apiFor(session).replaceMyAvatar(file)
  if (!result.ok) return fail('Check your current avatar before retrying.')
  // This example returns the new URL directly to the caller.
  return ok({ url: result.data.url })
}
```

Align the request limit at the proxy, Next.js and the backend. The 5 MB check assumes a compatible upload limit including multipart overhead. Prefer a verified direct upload flow for larger payloads.

```tsx
// features/users/components/AvatarForm.tsx
'use client'
import { useActionState } from 'react'
import { uploadAvatar } from '../actions/uploadAvatar'
import { SubmitButton } from '@/components/ui/SubmitButton'

export function AvatarForm() {
  const [state, action] = useActionState(uploadAvatar, null)
  return <form action={action}>
    <label htmlFor="avatar">Avatar</label>
    <input id="avatar" type="file" name="avatar" required accept="image/jpeg,image/png,image/webp" />
    <SubmitButton label="Upload avatar" />
    {state && !state.ok && <p role="alert">{state.message}</p>}
    {state?.ok && <p role="status">Avatar updated</p>}
  </form>
}
```

## Part 6 — Progressive enhancement

A native form action receives one FormData argument and returns void or a promise of void. Bind a two-parameter state action through the dispatcher shown above. For a plain Server Component form use a dedicated one-parameter action with a redirect or a compatible stateful form. Verify pending, validation, successful submission and a disabled-JavaScript navigation in the target router.

## Part 7 — redirect() placement

`redirect()` throws internally. It **must** be outside `try/catch`.

```ts
// features/products/actions/openProduct.ts
'use server'
import { redirect } from 'next/navigation'
import { requireServerSession } from '@/lib/auth'
import { z } from 'zod'

export async function openProduct(formData: FormData): Promise<void> {
  await requireServerSession()
  const id = z.uuid().safeParse(formData.get('id'))
  if (!id.success) redirect('/products')
  redirect('/products/' + id.data)
}
```

The destination must authorize the product read independently. Never redirect to an unvalidated URL from a form.

## Part 8 — Verification

- For protected operations resolve the actor and authorize the resource server-side. Validate runtime inputs and writable fields. Ignore caller-supplied authority.
- Check origin and CSRF assumptions through the actual proxy. Add only verified trusted origins when required. Enforce separate checks on cookie-authenticated API routes.
- Verify denial, stale state, double submit, unknown outcomes and refresh failure after a successful commit. Never expose raw server errors.
- Keep redirect outside catch blocks. Test keyboard feedback and accessible pending and success states.

## Mutation correctness gate

Server Actions are externally callable mutation endpoints: authenticate and authorize each operation, validate runtime input, and enforce tenant/resource ownership in the data access layer. Use idempotency for consequential writes. Dispatch useOptimistic updates inside an Action or transition; handle expected action errors and restore authoritative state on failure. Use updateTag in a Server Action only when supported and read-your-own-writes is required; revalidateTag(tag, "max") is stale-while-revalidate, not immediate consistency. Invalidate only affected data. Keep allowedOrigins narrowly scoped and verify the config shape against the installed Next.js release.
