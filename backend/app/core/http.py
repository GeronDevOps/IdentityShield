from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import Response
from fastapi.routing import APIRoute
from starlette.requests import HTTPConnection

from app.core.config import Settings
from app.core.limits import body_limit

COOKIE_NAME = "identityshield_session"


class JSONRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def dispatch(request: Request) -> Response:
            await require_json(request)
            return await handler(request)

        return dispatch


def require_origin(connection: HTTPConnection) -> None:
    settings: Settings = connection.app.state.settings
    if connection.headers.getlist("origin") != [settings.origin]:
        raise HTTPException(403)


async def require_json(request: Request) -> None:
    # Called from the JSON route before FastAPI parses the body.
    require_origin(request)
    require_json_content(request)


def require_json_content(request: Request) -> None:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415)
    declared = request.headers.get("content-length")
    if declared is not None:
        if not declared.isascii() or not declared.isdecimal() or len(declared) > 10:
            raise HTTPException(400)
        if int(declared) > body_limit(request.scope["path"]):
            raise HTTPException(413)
