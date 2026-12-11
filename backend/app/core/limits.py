from collections import deque
from time import monotonic

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

MAX_BODY_BYTES = 16_384
MESSAGE_BODY_BYTES = 131_072


def body_limit(path: str) -> int:
    return MESSAGE_BODY_BYTES if path == "/api/v1/analysis/message" else MAX_BODY_BYTES


class RollingLimit:
    def __init__(self, count: int, window_seconds: int = 60) -> None:
        self.count = count
        self.window_seconds = window_seconds
        self.hits: deque[float] = deque()

    async def __call__(self, request: Request) -> None:
        # A single event loop and worker share one bounded budget per local operation.
        now = monotonic()
        while self.hits and self.hits[0] <= now - self.window_seconds:
            self.hits.popleft()
        if len(self.hits) >= self.count:
            raise HTTPException(429, headers={"Retry-After": str(self.window_seconds)})
        self.hits.append(now)


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        limit = body_limit(scope["path"])
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > limit:
                response = JSONResponse(
                    {"detail": "Solicitud demasiado grande."}, 413,
                    headers={"Cache-Control": "no-store"},
                )
                await response(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break

        delivered = False

        async def bounded_receive() -> dict:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, bounded_receive, send)
