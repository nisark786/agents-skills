# FastAPI — WebSockets

Prescriptive patterns for real-time WebSocket connections. Run the **Intake** first.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Authentication**
> "Do WebSocket connections need to authenticate users?"

- Yes → use `[AUTH]` tags
- No → skip `[AUTH]` sections

**Q2 — Scale**
> "Will this run on multiple server instances (horizontal scaling)?"

- Yes → use `[REDIS]` tags — in-memory manager won't work across instances
- No → in-memory `ConnectionManager` is sufficient

**Q3 — Rooms / channels**
> "Do connections need to be grouped into rooms or channels?"

- Yes → use `[ROOMS]` tags
- No (broadcast to all) → use `[BROADCAST]` tags

---

## Part 1 — Dependencies

```bash
uv add websockets       # used by uvicorn internally, explicit for clarity

# [REDIS] multi-instance pub/sub
uv add redis
```

---

## Part 2 — Message envelope

All WebSocket messages use a consistent JSON envelope. Define once and use everywhere.

```python
# app/shared/ws_types.py
from enum import StrEnum
from typing import Any
from pydantic import BaseModel


class WsMessageType(StrEnum):
    MESSAGE = "message"
    PING = "ping"
    PONG = "pong"
    JOIN = "join"
    LEAVE = "leave"
    PRESENCE = "presence"
    ERROR = "error"


class WsMessage(BaseModel):
    type: WsMessageType
    payload: dict[str, Any] = {}

    @classmethod
    def ping(cls) -> "WsMessage":
        return cls(type=WsMessageType.PING)

    @classmethod
    def error(cls, detail: str) -> "WsMessage":
        return cls(type=WsMessageType.ERROR, payload={"detail": detail})

    @classmethod
    def presence(cls, user_ids: list[str]) -> "WsMessage":
        return cls(type=WsMessageType.PRESENCE, payload={"online": user_ids})
```

---

## Part 3 — [BROADCAST] In-memory connection manager

Place in `app/shared/ws_manager.py`. Instantiate once at module level — shared across all requests.

```python
import asyncio
import logging
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Single-instance manager. Use only when running one server process."""

    def __init__(self) -> None:
        # [BROADCAST] all connections
        self._connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        try:
            self._connections.remove(websocket)
        except ValueError:
            pass

    async def broadcast(self, message: dict) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(message)
            except RuntimeError:
                # Socket already closed
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    async def send_personal(self, websocket: WebSocket, message: dict) -> None:
        try:
            await websocket.send_json(message)
        except RuntimeError:
            self.disconnect(websocket)


manager = ConnectionManager()
```

---

## Part 4 — [ROOMS] Room-scoped connection manager

```python
# app/shared/ws_manager.py
import logging
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class RoomManager:
    """Single-instance manager with room scoping."""

    def __init__(self) -> None:
        # room_id → list of (websocket, user_id)
        self._rooms: dict[str, list[tuple[WebSocket, str]]] = {}

    async def connect(self, websocket: WebSocket, room_id: str, user_id: str) -> None:
        await websocket.accept()
        if room_id not in self._rooms:
            self._rooms[room_id] = []
        self._rooms[room_id].append((websocket, user_id))
        logger.info("User %s joined room %s", user_id, room_id)

    def disconnect(self, websocket: WebSocket, room_id: str) -> str | None:
        """Remove connection. Returns the user_id that left, or None."""
        connections = self._rooms.get(room_id, [])
        for i, (ws, uid) in enumerate(connections):
            if ws is websocket:
                connections.pop(i)
                if not connections:
                    del self._rooms[room_id]
                return uid
        return None

    async def broadcast_to_room(self, room_id: str, message: dict) -> None:
        connections = self._rooms.get(room_id, [])
        dead: list[WebSocket] = []
        for ws, _ in list(connections):
            try:
                await ws.send_json(message)
            except RuntimeError:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, room_id)

    async def send_personal(self, websocket: WebSocket, message: dict) -> None:
        try:
            await websocket.send_json(message)
        except RuntimeError:
            pass

    def get_online_users(self, room_id: str) -> list[str]:
        return [uid for _, uid in self._rooms.get(room_id, [])]


manager = RoomManager()
```

---

## Part 5 — Authenticated connection boundary

Use a same-origin Secure HttpOnly session cookie with an exact Origin allowlist, or a single-use short-lived connection ticket consumed atomically. Never put reusable credentials in URLs. Missing or unapproved browser Origin is rejected; non-browser clients need a separately documented authentication policy. Use the authoritative session verification contract in [dependency-injection.md](dependency-injection.md). Open a short database unit of work to check the session, tenant and room membership before accepting, and return only immutable principal identifiers. Recheck permissions for sensitive messages and on revocation or expiry; close revoked connections. Never keep an ORM session or ORM object alive across the receive loop.

The following is an interface-level design, not a runnable integration: implement and test the project's identity and room authorization adapters before enabling any socket endpoint.

---

## Part 6 — Heartbeat

Stale connections accumulate silently — a client that disconnects without sending a close frame stays in the manager forever. Heartbeat detects and removes them.

```python
import asyncio
from fastapi import WebSocket
from app.shared.ws_types import WsMessage


async def heartbeat(
    websocket: WebSocket,
    pong_event: asyncio.Event,
    interval: int = 30,
    timeout: int = 10,
) -> None:
    """
    Send ping every `interval` seconds. If no pong within `timeout` seconds, raise.
    Run as a concurrent task alongside the main receive loop.
    The main loop must call pong_event.set() when it receives a PONG — never call
    receive_json() here, as only one coroutine may read from a websocket at a time.
    """
    while True:
        await asyncio.sleep(interval)
        pong_event.clear()
        await websocket.send_json(WsMessage.ping().model_dump())
        try:
            async with asyncio.timeout(timeout):
                await pong_event.wait()
        except TimeoutError:
            raise RuntimeError("Heartbeat timeout — closing connection")
```

---

## Part 7 — Authorized room lifecycle

Pseudocode (application-specific adapters, not copy-ready Python):

1. Validate exact Origin and authenticate the cookie or atomically consume the connection ticket.
2. In a short database session, verify the principal's authoritative session and permission to join the requested room; close the session.
3. Accept and register only the authorized principal. Use bounded outbound queues and a single writer per connection. Ensure room subscriptions are tenant-scoped.
4. Receive bounded messages, validate their envelope and rate, and authorize each sensitive operation in a fresh unit of work. Publish durable messages only after commit, with idempotency and ordering defined by the domain.
5. On expiry, revocation, permission change, slow consumption or disconnect, cancel and await owned tasks, remove the connection and close gracefully.
6. For multi-instance fan-out, use shared messaging with authorization at the subscription boundary; reconcile missed events from a durable cursor where required.

Tests: unauthorized origin/room, invalid and replayed tickets, expired and revoked sessions, cross-tenant messages, malformed frames, bounded queues, disconnect cleanup and concurrent writers. The in-memory manager examples are transport primitives only, not authenticated endpoints.

---

## Part 8 — [REDIS] Multi-instance pub/sub

When running multiple API instances (K8s, ECS, etc.), the in-memory manager only knows about connections on its own process. Use Redis pub/sub to fan out messages across instances.

```python
# app/shared/ws_redis_manager.py
import asyncio
import json
import logging
import redis.asyncio as aioredis
from fastapi import WebSocket
from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisRoomManager:
    def __init__(self) -> None:
        self._local: dict[str, list[tuple[WebSocket, str]]] = {}
        self._redis: aioredis.Redis | None = None
        self._listeners: dict[str, asyncio.Task] = {}  # one listener task per room, not per connection

    async def _get_redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(str(settings.redis_url), decode_responses=True)
        return self._redis

    def _channel(self, room_id: str) -> str:
        return f"room:{room_id}"

    async def connect(self, websocket: WebSocket, room_id: str, user_id: str) -> None:
        await websocket.accept()
        is_first_connection = room_id not in self._local
        self._local.setdefault(room_id, []).append((websocket, user_id))

        if is_first_connection:
            # Start exactly one Redis listener per room — not one per connection
            redis = await self._get_redis()
            pubsub = redis.pubsub()
            await pubsub.subscribe(self._channel(room_id))
            self._listeners[room_id] = asyncio.create_task(
                self._redis_listener(pubsub, room_id)
            )

    async def _redis_listener(self, pubsub, room_id: str) -> None:
        async for raw in pubsub.listen():
            if raw["type"] != "message":
                continue
            message = json.loads(raw["data"])
            await self._broadcast_local(room_id, message)

    async def publish(self, room_id: str, message: dict) -> None:
        redis = await self._get_redis()
        await redis.publish(self._channel(room_id), json.dumps(message))

    async def broadcast_to_room(self, room_id: str, message: dict) -> None:
        # Publish to Redis — all instances (including this one) receive it
        await self.publish(room_id, message)

    async def _broadcast_local(self, room_id: str, message: dict) -> None:
        dead: list[WebSocket] = []
        for ws, _ in list(self._local.get(room_id, [])):
            try:
                await ws.send_json(message)
            except RuntimeError:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, room_id)

    def disconnect(self, websocket: WebSocket, room_id: str) -> str | None:
        connections = self._local.get(room_id, [])
        for i, (ws, uid) in enumerate(connections):
            if ws is websocket:
                connections.pop(i)
                if not connections:
                    del self._local[room_id]
                    task = self._listeners.pop(room_id, None)
                    if task:
                        task.cancel()
                return uid
        return None


manager = RedisRoomManager()
```

---

## Part 9 — Anti-patterns

| Wrong | Right |
|---|---|
| `accept()` before validating token | Validate token, then `accept()` |
| Global `list[WebSocket]` for all connections | Room-scoped `dict[room_id, list[...]]` |
| No `WebSocketDisconnect` handler | Always catch `WebSocketDisconnect` |
| Sending to closed socket without try/except | Wrap `send_json` in try/except `RuntimeError` |
| No heartbeat on long-lived connections | Ping every 30s, close on timeout |
| Blocking DB/CPU work inside WS handler | Use `await` for all I/O, `run_in_executor` for CPU |
| No cleanup in `finally` block | Always `manager.disconnect()` in `finally` |

---

## Checklist

- [ ] Token validated before `websocket.accept()` — rejected connections use `close(code=4001)`
- [ ] `WebSocketDisconnect` caught in every endpoint — connections cleaned up in `finally`
- [ ] `RuntimeError` caught on `send_json` — dead sockets removed from manager
- [ ] Heartbeat task running alongside receive loop — stale connections detected
- [ ] All messages use the `WsMessage` envelope — type + payload structure
- [ ] `[ROOMS]` `disconnect()` called in `finally` — user removed from presence list
- [ ] `[REDIS]` Redis pub/sub used when running multiple instances — in-memory manager not shared across processes
- [ ] Cookie + exact Origin or single-use connection ticket; no reusable credential in URL


## Mandatory production safety gate

Do not send reusable access/refresh tokens in query strings. Use a secure same-site session cookie with explicit Origin validation, or a narrowly scoped, short-lived, single-use connection ticket with log redaction. Validate authenticated tenant membership and room authorization before subscribing and authorize every sensitive message. The connection is not a permission grant for its lifetime: revalidate on expiry/revocation and disconnect when required. Do not retain a request database session for the lifetime of a socket; use a short session per authorization check or unit of work. Bound inbound message size, rate, outbound queue length and connection counts; disconnect slow consumers, validate schemas, and implement cancellation and backpressure. Test cross-origin hijacking, unauthorized rooms, revoked sessions, oversized frames, reconnect storms and slow consumers. Replace any token decoder examples with the canonical authentication contract in [authentication.md](authentication.md).
