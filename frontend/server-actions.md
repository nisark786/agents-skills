# Server Actions

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

Next.js 16 · React 19.3 · TypeScript strict · Zod v4

---

## The ActionResult pattern (mandatory)

Every Server Action returns `ActionResult<T>` — never throws to the client.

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

Rule: Every `'use server'` function returns `ActionResult<T>`. No exceptions.

---

## Part 1 — Basic mutation action

The canonical structure — auth first, validate second, mutate third, invalidate fourth.

```ts
// features/products/actions/createProduct.ts
'use server'
import { revalidateTag } from 'next/cache'
import { z } from 'zod'
import { ok, fail, type ActionResult } from '@/lib/action-result'
import { requireServerSession } from '@/lib/auth'

const schema = z.object({
  name: z.string().min(1, { error: 'Name is required' }),
  price: z.coerce.number().positive({ error: 'Price must be positive' }),
})

export async function createProduct(
  _prev: ActionResult,
  formData: FormData
): Promise<ActionResult<{ id: string }>> {
  // 1. Auth — always first, before anything else
  const session = await requireServerSession()

  // 2. Validate
  const parsed = schema.safeParse(Object.fromEntries(formData))
  if (!parsed.success) {
    return fail('Invalid input', z.flattenError(parsed.error).fieldErrors)
  }

  // 3. Mutate
  try {
    const product = await apiFor(session).createProduct(parsed.data)

    // 4. Invalidate cache
    revalidateTag('products', 'max')
    return ok({ id: product.id })
  } catch {
    return fail('Failed to create product. Please try again.')
  }
}
```

---

## Part 2 — useActionState (React 19)

`useActionState` replaces `useFormState`. Use it for all form-bound actions.

```tsx
// features/products/components/CreateProductForm.tsx
'use client'
import { useActionState } from 'react'
import { createProduct } from '../actions/createProduct'
import type { ActionResult } from '@/lib/action-result'

const initialState: ActionResult = { ok: false, message: '' }

export function CreateProductForm() {
  const [state, action, isPending] = useActionState(createProduct, initialState)

  return (
    <form action={action}>
      <div>
        <label htmlFor="name">Name</label>
        <input id="name" name="name" />
        {state.fieldErrors?.name && (
          <p role="alert" className="text-destructive text-sm">
            {state.fieldErrors.name[0]}
          </p>
        )}
      </div>

      <div>
        <label htmlFor="price">Price</label>
        <input id="price" name="price" type="number" step="0.01" />
        {state.fieldErrors?.price && (
          <p role="alert" className="text-destructive text-sm">
            {state.fieldErrors.price[0]}
          </p>
        )}
      </div>

      {!state.ok && state.message && (
        <p role="alert" className="text-destructive text-sm">{state.message}</p>
      )}

      <SubmitButton label="Create product" />
    </form>
  )
}
```

---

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
import { revalidateTag } from 'next/cache'
import { ok, fail, type ActionResult } from '@/lib/action-result'
import { requireServerSession } from '@/lib/auth'

const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_SIZE = 5 * 1024 * 1024 // 5MB

export async function uploadAvatar(
  _prev: ActionResult,
  formData: FormData
): Promise<ActionResult<{ url: string }>> {
  const session = await requireServerSession()
  const file = formData.get('avatar')

  if (!(file instanceof File)) return fail('No file provided')
  if (file.size > MAX_SIZE) return fail('File must be under 5MB')
  if (!ALLOWED_TYPES.includes(file.type)) return fail('Must be JPEG, PNG or WebP')

  try {
    // Backend verifies actual bytes, size, ownership and storage policy.
    const { url } = await apiFor(session).replaceMyAvatar(file)

    revalidateTag(`user-${session.user.id}`, 'max')
    return ok({ url })
  } catch {
    return fail('Upload failed. Please try again.')
  }
}
```

Form:

```tsx
<form action={uploadAvatar}>
  <input type="file" name="avatar" accept="image/jpeg,image/png,image/webp" />
  <SubmitButton label="Upload avatar" />
</form>
```

---

## Part 6 — Progressive enhancement

Server Actions work without JavaScript. For forms that must work without JS, use the action directly:

```tsx
// Works without JS — submits as standard form POST
<form action={createProduct}>
  <input name="name" required />
  <button type="submit">Create</button>
</form>
```

For JS-enhanced forms, wrap with `useActionState` (Part 2). The form still submits without JS via the native action attribute — `useActionState` enhances it, does not replace it.

---

## Part 7 — redirect() placement

`redirect()` throws internally. It **must** be outside `try/catch`.

```ts
'use server'
import { redirect } from 'next/navigation'
import { revalidateTag } from 'next/cache'

export async function deleteAccount(): Promise<ActionResult> {
  const session = await requireServerSession()
  try {
    await apiFor(session).deleteSelf()
    revalidateTag(`user-${session.user.id}`, 'max')
  } catch {
    return fail('Failed to delete account. Please try again.')
  }
  redirect('/goodbye') // outside try/catch — redirect() throws internally
}
```

**Wrong:**
```ts
try {
  await doWork()
  redirect('/success') // ❌ caught by catch — never redirects
} catch (e) {
  return fail('Error')
}
```

---

## Part 8 — Security rules

1. **Auth check is ALWAYS first** — before validation, before anything
2. **Validate all input with Zod** — never trust FormData directly
3. **Return `fail()` for auth and not-found errors uniformly** — do not reveal whether a resource exists: use the same message for "not found" and "not authorized"
4. **Never expose internal errors** — catch all db/service errors, return a generic `fail()` message
5. **CSRF protection** — built into Next.js 16 Server Actions for same-origin form submissions. For cross-origin use, add `allowedOrigins` in `next.config.ts`

```ts
// next.config.ts
const nextConfig: NextConfig = {
  experimental: {
    serverActions: { allowedOrigins: ['my-proxy.example.com'] },
  },
}
```

---

## Anti-patterns

| Wrong | Right |
|-------|-------|
| `throw new Error(...)` in a Server Action | `return fail('...')` |
| Auth check after validation | Auth check before everything |
| `redirect()` inside `try/catch` | `redirect()` outside `try/catch` |
| Mutating without invalidating | Always `revalidateTag` after every mutation |
| `useFormState` | `useActionState` (renamed in React 19) |
| Returning raw data without `ok`/`fail` | Always wrap in `ActionResult<T>` |
| Leaking "not found" vs "forbidden" distinction | Same error message for both |
| Trusting `formData.get('role')` from client | Derive role from session, never from input |

---

## Checklist

- [ ] Every action returns `ActionResult<T>`
- [ ] Auth check is the first line of every action
- [ ] All input validated with Zod `safeParse`
- [ ] `revalidateTag('tag', 'max')` called after every mutation
- [ ] `redirect()` is outside `try/catch`
- [ ] File uploads validate MIME type and size before processing
- [ ] No internal error messages (`e.message`) exposed to client
- [ ] `useActionState` used (not `useFormState`)
- [ ] `SubmitButton` is a separate child component (for `useFormStatus` to work)


## Mutation correctness gate

Server Actions are externally callable mutation endpoints: authenticate and authorize each operation, validate runtime input, and enforce tenant/resource ownership in the data access layer. Use idempotency for consequential writes. Dispatch useOptimistic updates inside an Action or transition; handle expected action errors and restore authoritative state on failure. Use updateTag in a Server Action only when supported and read-your-own-writes is required; revalidateTag(tag, "max") is stale-while-revalidate, not immediate consistency. Invalidate only affected data. Keep allowedOrigins narrowly scoped and verify the config shape against the installed Next.js release.
