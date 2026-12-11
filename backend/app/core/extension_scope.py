from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

EXTENSION_ID = "lfnpgefhclgbmaohidcoehoochpdimnm"
EXTENSION_ORIGIN = f"chrome-extension://{EXTENSION_ID}"
EXTENSION_PREFIX = "/api/v1/extension/"


class ExtensionCors:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.extension = CORSMiddleware(
            app, allow_origins=[EXTENSION_ORIGIN], allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        app = self.extension if scope["type"] == "http" and scope["path"].startswith(EXTENSION_PREFIX) else self.app
        await app(scope, receive, send)
