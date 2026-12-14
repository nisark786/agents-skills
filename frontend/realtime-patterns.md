# Real-time Patterns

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

## Part 3 — WebSocket with Zustand

For bidirectional real-time communication. Store the socket and all live state in Zustand — never in React state.

### Store

```ts
// features/chat/store/chatStore.ts
import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { Message } from '../types'

type ChatStore = {
  messages: Message[]
  connected: boolean
  socket: WebSocket | null
  connect: (roomId: string) => void
  disconnect: () => void
  sendMessage: (content: string) => void
  addMessage: (message: Message) => void
}

// Tracks reconnect delay outside store state to avoid triggering re-renders
let reconnectDelay = 1000

export const useChatStore = create<ChatStore>()(
  devtools(
    (set, get) => ({
      messages: [],
      connected: false,
      socket: null,

      connect: (roomId: string) => {
        const socket = new WebSocket(
          `${process.env.NEXT_PUBLIC_WS_URL}/rooms/${roomId}`
        )

        socket.onopen = () => {
          reconnectDelay = 1000 // reset on successful connect
          set({ connected: true }, false, 'chat/connected')
        }

        socket.onmessage = e => {
          const message = JSON.parse(e.data) as Message
          get().addMessage(message)
        }

        socket.onclose = () => {
          set({ connected: false, socket: null }, false, 'chat/disconnected')
          // Exponential backoff: 1s → 2s → 4s → … capped at 30s
          setTimeout(() => get().connect(roomId), reconnectDelay)
          reconnectDelay = Math.min(reconnectDelay * 2, 30000)
        }

        set({ socket }, false, 'chat/socket-set')
      },

      disconnect: () => {
        get().socket?.close()
        set(
          { socket: null, connected: false, messages: [] },
          false,
          'chat/reset'
        )
      },

      sendMessage: (content: string) => {
        const { socket, connected } = get()
        if (!socket || !connected) return
        socket.send(JSON.stringify({ type: 'message', content }))
      },

      addMessage: (message: Message) =>
        set(
          state => ({ messages: [...state.messages, message] }),
          false,
          'chat/message-added'
        ),
    }),
    { name: 'chat-store' }
  )
)
```

### Component

```tsx
// features/chat/components/ChatRoom.tsx
'use client'
import { useEffect } from 'react'
import { useChatStore } from '../store/chatStore'
import { MessageList } from './MessageList'
import { MessageInput } from './MessageInput'
import { ConnectionStatus } from './ConnectionStatus'

export function ChatRoom({ roomId }: { roomId: string }) {
  const connect = useChatStore(s => s.connect)
  const disconnect = useChatStore(s => s.disconnect)
  const messages = useChatStore(s => s.messages)
  const connected = useChatStore(s => s.connected)
  const sendMessage = useChatStore(s => s.sendMessage)

  useEffect(() => {
    connect(roomId)
    return () => disconnect()
  }, [roomId, connect, disconnect])

  return (
    <div className="flex h-full flex-col">
      <ConnectionStatus connected={connected} />
      <MessageList messages={messages} />
      <MessageInput onSend={sendMessage} disabled={!connected} />
    </div>
  )
}
```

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
import { useOffline } from 'next/offline'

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


## Production lifecycle gate (supersedes illustrative store)

Own a connection per authenticated subscription; cancel pending reconnect timers and detach handlers before intentional disconnect or room/account change. Reconnect only when the current connection generation is active, with bounded exponential backoff and jitter. Check readyState before sending, validate incoming payloads at runtime, cap message history and queue size, deduplicate by event ID, and resume from a server cursor where supported. Do not persist credentials in stores or URLs. Match the documented backend endpoint and message envelope; authenticate and authorize server-side. Test React Strict Mode cleanup, logout, stale callbacks, reconnect storms, malformed payloads and missed-event reconciliation.
