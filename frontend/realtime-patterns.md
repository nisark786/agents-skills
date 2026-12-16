# Real-time Patterns

> Ownership gate. When FastAPI owns a resource, use a request-scoped typed client for every read and write. Direct database snippets apply exclusively to Next-owned domains. Never duplicate policy, payment processing, search indexing or transactions in the UI. Server Actions must authenticate, validate, forward only approved fields and let the owning service authorize the operation. Client helpers below represent project-specific adapters.

Three approaches ordered by complexity. Start with polling; escalate only when polling is insufficient.

## Decision tree

```
Need real-time data?
├── Data changes every 3–60s, no instant push required
│   └── → Polling with TanStack Query  (always try this first)
├── Server must push without client poll
│   ├── Server-to-client only (notifications, feeds, status)
│   │   └── → Server-Sent Events (SSE)
│   └── Bidirectional (chat, collaborative editing, presence)
│       └── → WebSocket + Zustand
└── Data changes only on user action
    └── → invalidateQueries after mutation (not real-time at all)
```

---

## Part 1 — Polling with TanStack Query (default choice)

Use polling before reaching for SSE or WebSocket. It covers most dashboard and status-tracking use cases.

```ts
// features/orders/hooks/useOrderStatus.ts
import { useQuery } from '@tanstack/react-query'
import { orderKeys } from '../api/orderKeys'
import { getOrder } from '../api/orders.api'

export function useOrderStatus(orderId: string) {
  return useQuery({
    queryKey: orderKeys.detail(orderId),
    queryFn: () => getOrder(orderId),
    refetchInterval: query => {
      const status = query.state.data?.status
      // Stop polling once terminal state is reached
      if (status === 'delivered' || status === 'cancelled') return false
      return 3000
    },
    staleTime: 0, // always refetch — data must be fresh
  })
}
```

Rules:
- `staleTime: 0` for real-time data — never serve stale cache
- `refetchInterval` as a function — stop when terminal state reached, not a fixed boolean
- Do not poll faster than 2s — prefer 5–30s for most cases

---

## Part 2 — Server-Sent Events (SSE)

For server-push without bidirectional communication. Works over standard HTTP, no WebSocket upgrade needed.

### Route handler

```ts
// app/api/notifications/stream/route.ts
import { db } from '@/lib/db'
import { requireServerSession } from '@/lib/auth'
import { headers } from 'next/headers'

export async function GET() {
  const session = await requireServerSession()

  const stream = new ReadableStream({
    async start(controller) {
      const encoder = new TextEncoder()

      const send = (event: string, data: unknown) => {
        controller.enqueue(
          encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`)
        )
      }

      // Send initial state immediately on connect
      const notifications = await db.notification.findMany({
        where: { userId: session.user.id, read: false },
        orderBy: { createdAt: 'desc' },
        take: 20,
      })
      send('init', notifications)

      // Poll DB for new items and push to client
      const interval = setInterval(async () => {
        const newNotifs = await db.notification.findMany({
          where: {
            userId: session.user.id,
            read: false,
            createdAt: { gt: new Date(Date.now() - 6000) },
          },
        })
        if (newNotifs.length > 0) send('notification', newNotifs)
      }, 5000)

      // Cleanup when client disconnects
      return () => clearInterval(interval)
    },
  })

  return new Response(stream, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache',
      'Connection': 'keep-alive',
    },
  })
}
```

### Client hook

```ts
// features/notifications/hooks/useNotificationStream.ts
import { useEffect } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { notificationKeys } from '../api/notificationKeys'
import type { Notification } from '../types'

export function useNotificationStream() {
  const queryClient = useQueryClient()

  useEffect(() => {
    const es = new EventSource('/api/notifications/stream')

    es.addEventListener('init', e => {
      queryClient.setQueryData<Notification[]>(
        notificationKeys.list(),
        JSON.parse(e.data)
      )
    })

    es.addEventListener('notification', e => {
      queryClient.setQueryData<Notification[]>(
        notificationKeys.list(),
        (prev = []) => [...JSON.parse(e.data), ...prev]
      )
    })

    es.onerror = () => {
      // EventSource reconnects automatically unless explicitly closed.
      // Surface degraded status; close only on intentional cleanup or terminal policy.
    }

    return () => es.close()
  }, [queryClient])
}
```

Call it once at the app shell level:
```tsx
// app/(app)/layout.tsx
'use client'
import { useNotificationStream } from '@/features/notifications/hooks/useNotificationStream'

export default function AppLayout({ children }: { children: React.ReactNode }) {
  useNotificationStream()
  return <>{children}</>
}
```

---

## Part 3 — WebSocket lifecycle

Use a browser-scoped controller per authenticated subscription, not a global socket shared between unrelated users or rooms. Store serializable UI state separately. The following dependency-free controller is executable TypeScript and illustrates only lifecycle ownership; integrate a validated message schema, authenticated same-origin endpoint and server authorization separately.

```ts
export function connectRoom(
  url: string,
  onMessage: (data: unknown) => void,
  onStatus: (connected: boolean) => void,
) {
  let stopped = false
  let socket: WebSocket | undefined
  let timer: ReturnType<typeof setTimeout> | undefined
  let attempts = 0

  function open() {
    if (stopped) return
    const ws = new WebSocket(url)
    socket = ws
    ws.onopen = () => {
      if (stopped || socket !== ws) return
      onStatus(true)
    }
    ws.onmessage = event => {
      if (stopped || socket !== ws || typeof event.data !== "string") return
      try { onMessage(JSON.parse(event.data) as unknown) }
      catch { ws.close(1000, "Invalid message") }
    }
    ws.onclose = event => {
      if (stopped || socket !== ws) return
      socket = undefined
      onStatus(false)
      if (event.code === 1000 || event.code === 1008 || event.code >= 4000) return
      if (++attempts > 8) return
      const delay = Math.min(30_000, 1000 * 2 ** (attempts - 1))
      timer = setTimeout(open, delay * (0.5 + Math.random() * 0.5))
    }
  }

  open()
  return {
    send(data: string) {
      if (stopped || socket?.readyState !== WebSocket.OPEN) return false
      if (socket.bufferedAmount > 256 * 1024) return false
      socket.send(data)
      return true
    },
    disconnect() {
      stopped = true
      if (timer !== undefined) clearTimeout(timer)
      if (socket) {
        socket.onopen = socket.onmessage = socket.onclose = null
        socket.close()
        socket = undefined
      }
      onStatus(false)
    },
  }
}
```

Create the controller inside the owning effect and return disconnect from cleanup. Recreate only on subscription/account change; disconnect on logout. Validate the URL against the configured trusted endpoint (WSS in production); never include reusable credentials. Validate message schemas before state updates, cap history and reconcile missed events. The retry budget above is per controller lifetime; reset deliberately after a stable connection if the product requires it. Test with fake timers and a mock socket: intentional disconnect, pending timer cleanup, stale callbacks, terminal close codes, retry budget and React Strict Mode remount.

---

## Part 4 — Optimistic updates for real-time mutations

```tsx
// features/chat/components/MessageInput.tsx
'use client'
import { useOptimistic, useRef } from 'react'
import { useChatStore } from '../store/chatStore'
import type { Message } from '../types'

export function MessageInput({ onSend, disabled }: { onSend: (content: string) => void; disabled: boolean }) {
  const messages = useChatStore(s => s.messages)
  const inputRef = useRef<HTMLInputElement>(null)

  const [optimisticMessages, addOptimistic] = useOptimistic(
    messages,
    (state: Message[], content: string): Message[] => [
      ...state,
      {
        id: crypto.randomUUID(),
        content,
        status: 'sending',
        createdAt: new Date(),
        userId: 'me',
      },
    ]
  )

  function handleSend() {
    const content = inputRef.current?.value.trim()
    if (!content) return
    addOptimistic(content) // instant UI update
    onSend(content)        // server confirms via incoming WebSocket message
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <div className="flex gap-2 border-t p-4">
      <input ref={inputRef} className="flex-1" placeholder="Type a message..." />
      <button onClick={handleSend} disabled={disabled}>Send</button>
    </div>
  )
}
```

---

## Part 5 — Connection status banner

Always surface connection state. Users must know when they are disconnected.

```tsx
// features/chat/components/ConnectionStatus.tsx
export function ConnectionStatus({ connected }: { connected: boolean }) {
  if (connected) return null
  return (
    <div
      role="alert"
      aria-live="assertive"
      className="bg-yellow-50 px-4 py-2 text-sm text-yellow-800"
    >
      Reconnecting...
    </div>
  )
}
```

For SSE-based features (notifications), use the online status hook:
```tsx
// Import the application's tested online-status hook; not a Next.js API.
import { useOffline } from '@/hooks/use-offline'

export function StreamStatus() {
  const isOffline = useOffline()
  if (!isOffline) return null
  return (
    <div role="alert" aria-live="assertive" className="...">
      You are offline. Live updates paused.
    </div>
  )
}
```

---

## Part 6 — Presence (who is online)

For multi-user presence, use a managed service in production.

```ts
// Development / single-instance: in-process Map
// Production / multi-instance: Redis pub/sub, Pusher, Ably, or Liveblocks

// app/api/presence/route.ts
const onlineUsers = new Map<string, { userId: string; lastSeen: Date }>()

export async function POST(request: Request) {
  const session = await requireServerSession()
  onlineUsers.set(session.user.id, { userId: session.user.id, lastSeen: new Date() })
  // Prune users unseen for 60s
  for (const [id, user] of onlineUsers) {
    if (Date.now() - user.lastSeen.getTime() > 60_000) onlineUsers.delete(id)
  }
  return Response.json({ online: onlineUsers.size })
}
```

Client ping (every 30s):
```ts
useEffect(() => {
  const ping = () => fetch('/api/presence', { method: 'POST' })
  ping()
  const interval = setInterval(ping, 30_000)
  return () => clearInterval(interval)
}, [])
```

---

## Anti-patterns

- **WebSocket for data polling handles fine** — adds reconnect complexity and WS infrastructure for no gain
- **Storing WebSocket instance in React state** — triggers re-renders on connect/disconnect; store in Zustand
- **No reconnect on `socket.onclose`** — transient network drops must be handled; always reconnect with backoff
- **Missing `useEffect` cleanup** — not closing `EventSource`/`WebSocket` on unmount leaks connections
- **No connection status UI** — users are left confused when live updates stop silently
- **Real-time messages in TanStack Query** — use Zustand for live WebSocket state; TanStack Query for fetched snapshots

---

## Checklist

- [ ] Polling `refetchInterval` returns `false` when terminal state is reached
- [ ] SSE route has `Content-Type: text/event-stream`, `Cache-Control: no-cache`
- [ ] `EventSource` closed in `useEffect` return function
- [ ] WebSocket reconnects on `onclose` with backoff
- [ ] `WebSocket` closed in `useEffect` return function
- [ ] Connection status surfaced to user via `aria-live` region
- [ ] Optimistic updates used for outgoing messages
- [ ] WebSocket instance stored in Zustand, not React state
- [ ] Multi-instance deployments use Redis pub/sub or managed service for presence/pub-sub


## Production lifecycle gate

Own a connection per authenticated subscription; cancel pending reconnect timers and detach handlers before intentional disconnect or room/account change. Reconnect only when the current connection generation is active, with bounded exponential backoff and jitter. Check readyState before sending, validate incoming payloads at runtime, cap message history and queue size, deduplicate by event ID, and resume from a server cursor where supported. Do not persist credentials in stores or URLs. Match the documented backend endpoint and message envelope; authenticate and authorize server-side. Test React Strict Mode cleanup, logout, stale callbacks, reconnect storms, malformed payloads and missed-event reconciliation.
